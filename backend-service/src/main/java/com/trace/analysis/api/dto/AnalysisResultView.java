package com.trace.analysis.api.dto;

import tools.jackson.databind.JsonNode;

import java.time.Instant;

public record AnalysisResultView(
        AnalysisView analysis,
        String schemaVersion,
        String assessmentStatus,
        JsonNode assessment,
        Instant createdAt,
        Instant updatedAt
) {}