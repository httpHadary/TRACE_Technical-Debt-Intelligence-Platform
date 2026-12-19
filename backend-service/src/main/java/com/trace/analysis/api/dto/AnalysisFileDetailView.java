
package com.trace.analysis.api.dto;

import java.util.List;

public record AnalysisFileDetailView(
        long analysisId,
        AnalysisFilesView.FileView file,
        GitDetailView gitDetails,
        SonarDetailView sonarDetails,
        ArchitectureDetailView architectureDetails,
        List<SatdCommentView> satdComments
) {
    public record GitDetailView(
            Integer commitCount,
            Long linesAdded,
            Long linesDeleted,
            Long codeChurn,
            Integer contributorsCount,
            Integer windowDays,
            Integer commits21d,
            Integer commits30d,
            Integer commits90d,
            Integer commits180d,
            Long linesChurned21d,
            Long linesChurned30d,
            Long linesChurned90d,
            Long linesChurned180d,
            Double churnSlope21d,
            Double churnSlope30d,
            Double churnSlope90d,
            Double churnSlope180d,
            Double commitAcceleration,
            Double churnAcceleration,
            Double commitBurstiness180d,
            Double churnBurstiness180d,
            Double knowledgeFragmentation180d,
            Integer majorAuthorCommits
    ) {}

    public record SonarDetailView(
            Integer bugs,
            Integer vulnerabilities,
            Integer codeSmells,
            Integer violations,
            Integer blockerViolations,
            Integer criticalViolations,
            Integer majorViolations,
            Integer minorViolations,
            Integer infoViolations,
            Long sqaleIndex,
            Long reliabilityRemediationEffort,
            Long securityRemediationEffort,
            Long totalPrincipal,
            Double technicalDebtDensity,
            Double sqaleDebtRatio,
            Short sqaleRating,
            Short reliabilityRating,
            Short securityRating,
            Integer ncloc,
            Integer lines,
            Integer commentLines,
            Double commentLinesDensity,
            Integer complexity,
            Integer cognitiveComplexity,
            Integer duplicatedBlocks,
            Integer duplicatedLines,
            Double duplicatedLinesDensity,
            Integer classes,
            Integer functions,
            Integer statements
    ) {}

    public record ArchitectureDetailView(
            Integer incomingDependencies,
            Integer outgoingDependencies,
            Long sccId,
            Integer sccSize
    ) {}

    public record SatdCommentView(
            long commentId,
            Integer lineStart,
            Integer lineEnd,
            String commentText,
            String satdType,
            Double confidence,
            String modelVersion
    ) {}
}
