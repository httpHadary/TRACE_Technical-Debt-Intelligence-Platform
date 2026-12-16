import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.IdentifierTree;
import com.sun.source.tree.MemberReferenceTree;
import com.sun.source.tree.MemberSelectTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;

import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;
import javax.lang.model.element.VariableElement;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.ToolProvider;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Stream;

public class AttributedEdges {
    private record Owner(Path path, String type) {}

    private static String path(Path root, CompilationUnitTree tree) {
        return root.relativize(Path.of(tree.getSourceFile().toUri())).toString();
    }

    public static void main(String[] args) throws IOException {
        Path root = Path.of(args[0]).toRealPath();
        Path empty = Path.of(args[1]).toRealPath();
        List<Path> paths;
        try (Stream<Path> walk = Files.walk(root)) {
            paths = walk.filter(p -> Files.isRegularFile(p) && !Files.isSymbolicLink(p) && p.toString().endsWith(".java"))
                    .sorted().toList();
        }
        if (paths.isEmpty() || paths.size() > 500 || paths.stream().map(Path::toString).anyMatch(p -> p.contains("\t") || p.contains("\n"))) {
            throw new IllegalArgumentException("Java source scope must contain 1–500 regular named sources");
        }

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (var manager = compiler.getStandardFileManager(diagnostics, null, StandardCharsets.UTF_8)) {
            var command = List.of("-proc:none", "-classpath", empty.toString(),
                    "-sourcepath", empty.toString(), "--release", "17");
            JavacTask task = (JavacTask) compiler.getTask(null, manager, diagnostics, command, null,
                    manager.getJavaFileObjectsFromPaths(paths));
            Iterable<? extends CompilationUnitTree> parsed = task.parse();
            task.analyze();
            Trees trees = Trees.instance(task);
            Set<String> references = new TreeSet<>();
            for (CompilationUnitTree unit : parsed) {
                String source = path(root, unit);
                new TreePathScanner<Void, Void>() {
                    void record() {
                        var nodePath = getCurrentPath();
                        Element element = trees.getElement(nodePath);
                        if (element == null) {
                            return;
                        }
                        Element declared = element;
                        while (declared != null && !(declared instanceof TypeElement)) {
                            declared = declared.getEnclosingElement();
                        }
                        if (!(declared instanceof TypeElement type)) {
                            return;
                        }
                        var destination = trees.getPath(type);
                        if (destination == null) {
                            return;
                        }
                        var owner = new Owner(Path.of(path(root, destination.getCompilationUnit())),
                                type.getQualifiedName().toString());
                        if (owner.path().toString().equals(source)) {
                            return;
                        }
                        long offset = trees.getSourcePositions().getStartPosition(unit, nodePath.getLeaf());
                        if (offset < 0) {
                            return;
                        }
                        String kind = element.getKind().name();
                        boolean constant = element instanceof VariableElement variable && variable.getConstantValue() != null;
                        String symbol = element.equals(type) ? type.getSimpleName().toString() : element.getSimpleName().toString();
                        references.add(String.join("\t", "EDGE", source, owner.path().toString(),
                                Long.toString(unit.getLineMap().getLineNumber(offset)), owner.type(), kind,
                                symbol, Boolean.toString(constant)));
                    }

                    @Override
                    public Void visitIdentifier(IdentifierTree node, Void unused) {
                        record();
                        return super.visitIdentifier(node, unused);
                    }

                    @Override
                    public Void visitMemberSelect(MemberSelectTree node, Void unused) {
                        record();
                        return super.visitMemberSelect(node, unused);
                    }

                    @Override
                    public Void visitMemberReference(MemberReferenceTree node, Void unused) {
                        record();
                        return super.visitMemberReference(node, unused);
                    }
                }.scan(unit, null);
            }
            long errors = diagnostics.getDiagnostics().stream().filter(d -> d.getKind() == Diagnostic.Kind.ERROR).count();
            System.out.println("STATUS\t" + paths.size() + "\t" + errors);
            for (var diagnostic : diagnostics.getDiagnostics()) {
                if (diagnostic.getKind() == Diagnostic.Kind.ERROR) {
                    System.out.println("ERROR\t" + diagnostic.getCode() + "\t" + diagnostic.getLineNumber());
                }
            }
            references.forEach(System.out::println);
        }
    }
}
