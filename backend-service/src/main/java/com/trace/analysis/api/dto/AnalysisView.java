package com.trace.analysis.api.dto;

import java.time.Instant;
import java.util.List;

public record AnalysisView(long id, String repository, String branch, String commitSha, Instant commitDate,
                           String status, String currentStage, String errorMessage,
                           Instant createdAt, Instant startedAt, Instant finishedAt,
                           List<StageView> stages) {

    public record StageView(String stage, int attempt, String status, Instant startedAt,
                            Instant finishedAt, String errorMessage) {}

    public AnalysisView withStages(List<StageView> stages) {
        return new AnalysisView(id, repository, branch, commitSha, commitDate, status, currentStage,
                errorMessage, createdAt, startedAt, finishedAt, stages);
    }
}
