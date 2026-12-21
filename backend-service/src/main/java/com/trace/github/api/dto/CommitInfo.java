package com.trace.github.api.dto;

import java.time.Instant;
import java.util.List;

/** additions/deletions/filesChanged are only filled for the single-commit endpoint. */
public record CommitInfo(String sha, String message, String authorName, String authorLogin,
                         String authorAvatarUrl, Instant date, String url, List<String> parents,
                         Integer additions, Integer deletions, Integer filesChanged) {}
