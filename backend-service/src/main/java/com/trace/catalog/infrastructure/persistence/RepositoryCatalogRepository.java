package com.trace.catalog.infrastructure.persistence;

import com.trace.github.api.dto.GithubRepo;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

import java.sql.Types;
import java.util.Collection;

/** SQL for repositories, user_repositories and repository_languages. No GitHub calls, no transactions: see RepositorySyncService. */
@Repository
public class RepositoryCatalogRepository {

    private final JdbcClient jdbc;

    public RepositoryCatalogRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public long upsert(GithubRepo repo) {
        GithubRepo.Owner owner = repo.owner();
        if (owner == null || owner.id() == null) {
            throw new IllegalStateException("GitHub repository response has no owner id");
        }
        return jdbc.sql("""
                        INSERT INTO repositories (github_repository_id, owner_github_id, owner_github_username, owner_type,
                                                  repo_name, full_name, description, repo_url, clone_url,
                                                  default_branch, primary_language, is_private, synced_at)
                        VALUES (:githubId, :ownerId, :ownerLogin, CAST(:ownerType AS repo_owner_type),
                                :name, :fullName, :description, :url, :cloneUrl,
                                :defaultBranch, :language, :isPrivate, now())
                        ON CONFLICT (github_repository_id) DO UPDATE SET
                            owner_github_id       = EXCLUDED.owner_github_id,
                            owner_github_username = EXCLUDED.owner_github_username,
                            owner_type            = EXCLUDED.owner_type,
                            repo_name             = EXCLUDED.repo_name,
                            full_name             = EXCLUDED.full_name,
                            description           = EXCLUDED.description,
                            repo_url              = EXCLUDED.repo_url,
                            clone_url             = EXCLUDED.clone_url,
                            default_branch        = EXCLUDED.default_branch,
                            primary_language      = EXCLUDED.primary_language,
                            is_private            = EXCLUDED.is_private,
                            synced_at             = now()
                        RETURNING repository_id
                        """)
                .param("githubId", repo.id())
                .param("ownerId", owner.id())
                .param("ownerLogin", owner.login())
                .param("ownerType", "Organization".equals(owner.type()) ? "Organization" : "User")
                .param("name", repo.name())
                .param("fullName", repo.fullName())
                .param("description", repo.description(), Types.VARCHAR)
                .param("url", repo.htmlUrl())
                .param("cloneUrl", repo.cloneUrl())
                .param("defaultBranch", repo.defaultBranch(), Types.VARCHAR)
                .param("language", repo.language(), Types.VARCHAR)
                .param("isPrivate", Boolean.TRUE.equals(repo.isPrivate()))
                .query(Long.class)
                .single();
    }

    public void linkUser(long userId, long repositoryId, GithubRepo repo) {
        boolean canPush = repo.permissions() != null && Boolean.TRUE.equals(repo.permissions().push());
        jdbc.sql("""
                        INSERT INTO user_repositories (user_id, repository_id, permission)
                        VALUES (:userId, :repositoryId, CAST(:permission AS repo_permission))
                        ON CONFLICT (user_id, repository_id) DO UPDATE SET permission = EXCLUDED.permission
                        """)
                .param("userId", userId)
                .param("repositoryId", repositoryId)
                .param("permission", canPush ? "read_write" : "read_only")
                .update();
    }

    /** Makes repository_languages match exactly the given set. */
    public void replaceLanguages(long repositoryId, Collection<String> languages) {
        jdbc.sql("DELETE FROM repository_languages WHERE repository_id = :id")
                .param("id", repositoryId)
                .update();
        for (String language : languages) {
            jdbc.sql("INSERT INTO repository_languages (repository_id, language) VALUES (:id, :language)")
                    .param("id", repositoryId)
                    .param("language", language)
                    .update();
        }
    }

    /** Drops the user's access links to repos that GitHub no longer lists for them. Returns the number removed. */
    public int removeLinksExcept(long userId, Collection<Long> keepGithubRepositoryIds) {
        if (keepGithubRepositoryIds.isEmpty()) {
            return jdbc.sql("DELETE FROM user_repositories WHERE user_id = :userId")
                    .param("userId", userId)
                    .update();
        }
        return jdbc.sql("""
                        DELETE FROM user_repositories ur
                        USING repositories r
                        WHERE ur.repository_id = r.repository_id
                          AND ur.user_id = :userId
                          AND r.github_repository_id NOT IN (:keep)
                        """)
                .param("userId", userId)
                .param("keep", keepGithubRepositoryIds)
                .update();
    }
}
