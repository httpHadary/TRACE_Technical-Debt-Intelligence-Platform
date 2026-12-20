package com.trace.analysis.api.dto;

import java.util.List;

public record AnalysisFilesView(
        long analysisId,
        int page,
        int size,
        long totalElements,
        int totalPages,
        String sort,
        List<FileView> items
) {
    public record FileView(
            long fileId,
            String path,
            String fileName,
            String language,
            RiskView risk,
            RemediationView remediation,
            MetricsView metrics,
            AnalysisDebtTrendView.ForecastView forecasts
    ) {
        public FileView(long fileId, String path, String fileName, String language,
                        RiskView risk, RemediationView remediation, MetricsView metrics) {
            this(fileId, path, fileName, language, risk, remediation, metrics,
                    new AnalysisDebtTrendView.ForecastView("UNAVAILABLE", List.of()));
        }
    }

    public record RiskView(
            String priority,
            String priorityStatus,
            String evidenceStatus,
            String modelStatus,
            Double riskScore,
            String riskLevel,
            Double priorityScore,
            Integer priorityRank,
            String modelVersion,
            String reason
    ) {}

    public record RemediationView(
            Double baseMinutes,
            Double adjustedMinutes
    ) {}

    public record MetricsView(
            GitView git,
            SonarView sonar,
            ArchitectureView architecture
    ) {}

    public record GitView(
            Integer commits90d,
            Long linesAdded,
            Long linesDeleted,
            Long codeChurn,
            Integer contributorsCount
    ) {}

    public record SonarView(
            Integer bugs,
            Integer vulnerabilities,
            Integer codeSmells,
            Integer violations,
            Long sqaleIndex,
            Integer ncloc,
            Integer complexity,
            Integer cognitiveComplexity,
            Double duplicatedLinesDensity
    ) {}

    public record ArchitectureView(
            Integer incomingDependencies,
            Integer outgoingDependencies,
            Long sccId,
            Integer sccSize
    ) {}
}
