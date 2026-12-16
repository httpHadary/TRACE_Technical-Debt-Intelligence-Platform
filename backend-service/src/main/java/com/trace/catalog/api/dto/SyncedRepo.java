package com.trace.catalog.api.dto;

import java.util.List;

public record SyncedRepo(long repositoryId, String fullName, List<String> languages) {}
