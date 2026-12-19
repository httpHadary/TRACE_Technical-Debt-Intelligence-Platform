package com.trace.analysis.api.dto;

import java.util.List;

public record AnalysisCommentsView(
        long analysisId,
        int page,
        int size,
        long totalElements,
        int totalPages,
        List<CommentView> items
) {
    public record CommentView(
            long commentId,
            long fileId,
            String path,
            String fileName,
            Integer lineStart,
            Integer lineEnd,
            String commentText,
            String satdType,
            Double confidence,
            String modelVersion
    ) {}
}