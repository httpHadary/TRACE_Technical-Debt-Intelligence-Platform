
package com.trace.analysis.api.dto;

import java.math.BigDecimal;
import java.util.List;

public record AnalysisDependenciesView(
        long analysisId,
        long totalNodes,
        long totalEdges,
        List<NodeView> nodes,
        List<EdgeView> edges
) {
    public record NodeView(
            long fileId,
            String path,
            String fileName,
            String language,
            Long sccId,
            Integer sccSize
    ) {}

    public record EdgeView(
            long dependencyId,
            long sourceFileId,
            long targetFileId,
            int dependencyCount,
            List<String> dependencyTypes,
            BigDecimal weight,
            Boolean cyclic,
            Boolean pointingUpwards,
            List<String> sourceDeclarations,
            List<String> targetDeclarations,
            List<String> sourceKinds,
            List<String> targetKinds
    ) {}
}
