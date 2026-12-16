package com.trace.github.api.dto;

import java.util.Map;

/** Repo overview plus the language breakdown (language -> bytes). */
public record RepoDetails(GithubRepo repo, Map<String, Long> languages) {}
