package com.trace.analysis.api.dto;

/** Body of POST /api/analyses. {@code repository} is "owner/name". */
public record AnalysisRequest(String repository, String branch, String commitSha) {}
