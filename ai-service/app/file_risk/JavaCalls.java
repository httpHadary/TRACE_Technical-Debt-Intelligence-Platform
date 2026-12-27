import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;
import javax.lang.model.element.*;
import javax.lang.model.type.TypeKind;
import javax.tools.*;

/** JDK 17 call ledger for review. Never runs annotation processors or application code. */
public final class JavaCalls extends TreePathScanner<Void, Void> {
    private final Path root;
    private final Trees trees;
    private final CompilationUnitTree unit;
    private final String source;
    private int calls;
    private int missing;

    private JavaCalls(Path root, Trees trees, CompilationUnitTree unit) {
        this.root = root;
        this.trees = trees;
        this.unit = unit;
        this.source = relative(unit);
    }

    private String relative(CompilationUnitTree file) {
        return root.relativize(Path.of(file.getSourceFile().toUri())).toString();
    }

    private void record(ExpressionTree node, String selector) {
        long end = trees.getSourcePositions().getEndPosition(unit, node);
        if (end <= 0) return; // javac synthesizes constructor invocations
        calls++;
        Element symbol = trees.getElement(getCurrentPath());
        if (!(symbol instanceof ExecutableElement method)
                || !(method.getEnclosingElement() instanceof TypeElement owner)
                || owner.asType().getKind() == TypeKind.ERROR) {
            missing++;
            return;
        }
        String type = owner.getQualifiedName().toString();
        TreePath target = trees.getPath(owner);
        String file = target == null ? "" : relative(target.getCompilationUnit());
        Deprecated obsolete = method.getAnnotation(Deprecated.class);
        String status = obsolete == null ? "CURRENT" : obsolete.forRemoval() ? "REMOVAL" : "DEPRECATED";
        String line = Long.toString(unit.getLineMap().getLineNumber(end - 1));
        System.out.println(String.join("\t", "CALL", source, line, type, selector, status, file));
    }

    @Override public Void visitMethodInvocation(MethodInvocationTree call, Void ignored) {
        ExpressionTree select = call.getMethodSelect();
        String name = select instanceof MemberSelectTree member
                ? member.getIdentifier().toString() : select.toString();
        record(select, name);
        return super.visitMethodInvocation(call, ignored);
    }

    @Override public Void visitNewClass(NewClassTree call, Void ignored) {
        record(call.getIdentifier(), "<init>");
        return super.visitNewClass(call, ignored);
    }

    @Override public Void visitMemberReference(MemberReferenceTree ref, Void ignored) {
        record(ref, ref.getName().toString());
        return super.visitMemberReference(ref, ignored);
    }

    public static void main(String[] args) throws IOException {
        Path root = Path.of(args[0]).toRealPath();
        List<Path> sources;
        try (Stream<Path> files = Files.walk(root)) {
            sources = files.filter(p -> Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
                    .filter(p -> p.toString().endsWith(".java"))
                    .filter(p -> !p.getFileName().toString().equals("module-info.java"))
                    .sorted().toList();
        }
        if (sources.isEmpty() || sources.stream().anyMatch(p -> p.toString().matches("(?s).*[\\t\\r\\n].*"))) {
            throw new IllegalArgumentException("Expected regular Java sources with single-line names");
        }
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (var manager = compiler.getStandardFileManager(diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            manager.setLocationFromPaths(StandardLocation.CLASS_PATH, List.of());
            manager.setLocationFromPaths(StandardLocation.SOURCE_PATH, List.of());
            var options = List.of("--release", "17", "-proc:none", "-Xmaxerrs", "100000");
            var task = (JavacTask) compiler.getTask(null, manager, diagnostics, options, null,
                    manager.getJavaFileObjectsFromPaths(sources));
            var parsed = task.parse();
            task.analyze();
            var trees = Trees.instance(task);
            int calls = 0, unresolved = 0;
            for (var unit : parsed) {
                var scanner = new JavaCalls(root, trees, unit);
                scanner.scan(unit, null);
                calls += scanner.calls;
                unresolved += scanner.missing;
            }
            long errors = diagnostics.getDiagnostics().stream().filter(d -> d.getKind() == Diagnostic.Kind.ERROR).count();
            System.out.printf("STATUS\t%d\t%d\t%d\t%d%n", sources.size(), calls, unresolved, errors);
        }
    }
}
