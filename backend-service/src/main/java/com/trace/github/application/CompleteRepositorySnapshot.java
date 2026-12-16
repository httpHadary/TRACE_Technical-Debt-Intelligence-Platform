package com.trace.github.application;

import com.trace.github.api.dto.GithubRepo;

import java.util.List;

/**
 * A repository list whose GitHub pagination has completed successfully.
 *
 * An empty snapshot is valid: it means GitHub successfully confirmed that
 * the authenticated user currently has no accessible repositories.
 */
public record CompleteRepositorySnapshot(List<GithubRepo> repositories) {

    public CompleteRepositorySnapshot {
        repositories = List.copyOf(repositories);
    }
}