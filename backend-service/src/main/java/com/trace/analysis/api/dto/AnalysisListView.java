package com.trace.analysis.api.dto;

import java.util.List;

public record AnalysisListView(
        int page,
        int size,
        long totalElements,
        int totalPages,
        List<AnalysisView> items
) {}