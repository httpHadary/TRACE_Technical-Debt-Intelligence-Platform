package com.trace.catalog.application;

import com.trace.catalog.infrastructure.persistence.RepositoryCatalogRepository;
import com.trace.catalog.api.dto.SyncResult;
import com.trace.catalog.api.dto.SyncedRepo;
import com.trace.github.application.CompleteRepositorySnapshot;
import com.trace.github.api.dto.GithubRepo;
import com.trace.github.api.dto.RepoDetails;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;


/**
 * The single place where GitHub repository data is written to the database. Browsing endpoints stay
 * read-only; the database is only updated through the explicit sync endpoints and when an analysis is requested.
 */
@Service
public class RepositorySyncService {

    private final RepositoryCatalogRepository catalog;

    public RepositorySyncService(RepositoryCatalogRepository catalog) {
        this.catalog = catalog;
    }

    /**
     * Mirrors the user's complete accessible-repo list: upserts every repo, links it to the user, and removes
     * links to repos that are no longer listed. Languages are not fetched here (one GitHub call per repo);
     * they are filled by {@link #syncOne} when a repo is synced individually or analysed.
     * Only call this with a complete list: pruning a truncated list would drop valid access links.
     */
    @Transactional
    public SyncResult syncAll(long userId, CompleteRepositorySnapshot snapshot) {
        List<GithubRepo> repos = snapshot.repositories();

        for (GithubRepo repo : repos) {
            long id = catalog.upsert(repo);
            catalog.linkUser(userId, id, repo);
        }

        int removed = catalog.removeLinksExcept(
                userId,
                repos.stream().map(GithubRepo::id).toList()
        );

        return new SyncResult(repos.size(), removed);
    }

    /** One repo with its language breakdown; returns the internal repository id. */
    @Transactional
    public SyncedRepo syncOne(long userId, RepoDetails details) {
        GithubRepo repo = details.repo();
        long id = catalog.upsert(repo);
        catalog.linkUser(userId, id, repo);
        List<String> languages = details.languages().keySet().stream().sorted().toList();
        catalog.replaceLanguages(id, languages);
        return new SyncedRepo(id, repo.fullName(), languages);
    }
}
