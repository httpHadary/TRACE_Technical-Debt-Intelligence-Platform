package com.trace.github.api.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
public record BranchSummary(String name, @JsonProperty("isProtected") boolean isProtected, String headSha) {}
