package com.trace.github.application;

import com.trace.common.exception.ResourceNotFoundException;
import com.trace.github.api.dto.*;
import com.trace.github.domain.exception.RepositoryLimitExceededException;
import com.trace.github.infrastructure.client.dto.GithubApiModels;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;
import org.springframework.web.util.UriBuilder;

import java.net.URI;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

import java.util.regex.Matcher;
import java.util.regex.Pattern;


@Service
public class GithubService {

    private static final int PER_PAGE = 100; // GitHub's maximum

    private final RestClient client;
    private final int maxPages;

    private static final Pattern LINK_REL_PATTERN = Pattern.compile(
            "(?:^|;)\\s*rel\\s*=\\s*(?:\"([^\"]+)\"|'([^']+)'|([^;,\\s]+))",
            Pattern.CASE_INSENSITIVE
    );

    public GithubService(RestClient githubRestClient,
                         @Value("${github.api.max-pages:50}") int maxPages) {
        if (maxPages < 1) {
            throw new IllegalArgumentException("github.api.max-pages must be at least 1");
        }
        this.client = githubRestClient;
        this.maxPages = maxPages;
    }

    /**
     * Fetches every repository the token's user owns, collaborates on,
     * or can access through an organization.
     *
     * GitHub's Link response header determines whether another page exists.
     * We never return a partial snapshot: if another page exists after the
     * configured safety limit, the operation fails.
     *
     * @throws RepositoryLimitExceededException if another page exists after
     *         the maximum number of allowed requests
     */
    public CompleteRepositorySnapshot fetchAllRepos(String accessToken) {
        List<GithubRepo> allRepos = new ArrayList<>();

        for (int page = 1; page <= maxPages; page++) {
            final int currentPage = page;

            ResponseEntity<List<GithubRepo>> response = getEntity(
                    accessToken,
                    uri -> uri.path("/user/repos")
                            .queryParam("per_page", PER_PAGE)
                            .queryParam("page", currentPage)
                            .queryParam("sort", "updated")
                            .queryParam("visibility", "all")
                            .queryParam("affiliation", "owner,collaborator,organization_member")
                            .build(),
                    new ParameterizedTypeReference<List<GithubRepo>>() {}
            );

            List<GithubRepo> batch = response.getBody();
            if (batch != null) {
                allRepos.addAll(batch);
            }

            boolean hasNextPage = hasNext(response.getHeaders());

            if (!hasNextPage) {
                return new CompleteRepositorySnapshot(allRepos);
            }

            if (page == maxPages) {
                throw new RepositoryLimitExceededException(maxPages * PER_PAGE);
            }
        }

        // The loop always returns or throws. This is only a defensive fallback.
        throw new IllegalStateException("Repository pagination ended unexpectedly");
    }

    // ------------------------------------------------------------------
    // Organisations
    // ------------------------------------------------------------------

    /** Organisations the user belongs to (needs the read:org scope to include private memberships). */
    public List<OrgSummary> fetchOrgs(String accessToken) {
        List<OrgSummary> all = new ArrayList<>();
        for (int page = 1; page <= maxPages; page++) {
            final int currentPage = page;
            List<GithubApiModels.Org> batch = client.get()
                    .uri(u -> u.path("/user/orgs")
                            .queryParam("per_page", PER_PAGE)
                            .queryParam("page", currentPage)
                            .build())
                    .headers(h -> h.setBearerAuth(accessToken))
                    .retrieve()
                    .body(new ParameterizedTypeReference<List<GithubApiModels.Org>>() {});
            if (batch == null || batch.isEmpty()) break;
            batch.forEach(o -> all.add(new OrgSummary(o.id(), o.login(), o.description(), o.avatarUrl())));
            if (batch.size() < PER_PAGE) break;
        }
        return all;
    }

    // ------------------------------------------------------------------
    // Single repository, branches, commits
    // ------------------------------------------------------------------

    public GithubRepo fetchRepo(String token, String owner, String repo) {
        GithubInputs.owner(owner);
        GithubInputs.repo(repo);
        return get(token, u -> u.path("/repos/{owner}/{repo}").build(owner, repo), GithubRepo.class);
    }

    public RepoDetails fetchRepoDetails(String token, String owner, String repo) {
        GithubRepo details = fetchRepo(token, owner, repo);
        Map<String, Long> languages = get(token,
                u -> u.path("/repos/{owner}/{repo}/languages").build(owner, repo),
                new ParameterizedTypeReference<Map<String, Long>>() {});
        return new RepoDetails(details, languages == null ? Map.of() : languages);
    }

    public PageResult<BranchSummary> fetchBranches(String token, String owner, String repo, int page, int perPage) {
        GithubInputs.owner(owner);
        GithubInputs.repo(repo);
        GithubInputs.page(page);
        GithubInputs.perPage(perPage);
        ResponseEntity<List<GithubApiModels.Branch>> response;
        try {
            response = getEntity(token,
                    u -> u.path("/repos/{owner}/{repo}/branches")
                            .queryParam("per_page", perPage)
                            .queryParam("page", page)
                            .build(owner, repo),
                    new ParameterizedTypeReference<List<GithubApiModels.Branch>>() {});
        } catch (HttpClientErrorException.Conflict e) {
            return emptyPage(page, perPage); // GitHub answers 409 for a repository that has no commits yet
        }
        List<GithubApiModels.Branch> batch = response.getBody();
        List<BranchSummary> items = (batch == null ? List.<GithubApiModels.Branch>of() : batch).stream()
                .map(b -> new BranchSummary(b.name(), b.isProtected(), b.commit() == null ? null : b.commit().sha()))
                .toList();
        return new PageResult<>(items, page, perPage, hasNext(response.getHeaders()));
    }

    /** Head commit sha of a branch. */
    public String fetchBranchHeadSha(String token, String owner, String repo, String branch) {
        return fetchBranch(token, owner, repo, branch).commit().sha();
    }

    public BranchDetails fetchBranchDetails(String token, String owner, String repo, String branch) {
        GithubRepo repository = fetchRepo(token, owner, repo);
        GithubApiModels.Branch b = fetchBranch(token, owner, repo, branch);
        String defaultBranch = repository.defaultBranch();
        boolean isDefault = branch.equals(defaultBranch);

        Integer ahead = null;
        Integer behind = null;
        if (!isDefault && defaultBranch != null) {
            String defaultHead = fetchBranch(token, owner, repo, defaultBranch).commit().sha();
            // default...branch: ahead_by = commits only on this branch, behind_by = commits only on default
            GithubApiModels.Compare c = compare(token, owner, repo, defaultHead, b.commit().sha());
            ahead = c.aheadBy();
            behind = c.behindBy();
        }

        List<CommitInfo> recent = fetchCommits(token, owner, repo, branch, 1, 10).items();
        CommitInfo head = recent.isEmpty() ? null : recent.get(0);
        return new BranchDetails(repository.fullName(), b.name(), b.isProtected(), isDefault,
                defaultBranch, head, ahead, behind, recent);
    }

    public PageResult<CommitInfo> fetchCommits(String token, String owner, String repo, String branch,
                                               int page, int perPage) {
        GithubInputs.owner(owner);
        GithubInputs.repo(repo);
        GithubInputs.branch(branch);
        GithubInputs.page(page);
        GithubInputs.perPage(perPage);
        ResponseEntity<List<GithubApiModels.Commit>> response;
        try {
            response = getEntity(token,
                    u -> u.path("/repos/{owner}/{repo}/commits")
                            .queryParam("sha", "{sha}")
                            .queryParam("per_page", perPage)
                            .queryParam("page", page)
                            .build(Map.of("owner", owner, "repo", repo, "sha", branch)),
                    new ParameterizedTypeReference<List<GithubApiModels.Commit>>() {});
        } catch (HttpClientErrorException.Conflict e) {
            return emptyPage(page, perPage); // empty repository
        }
        List<GithubApiModels.Commit> batch = response.getBody();
        List<CommitInfo> items = (batch == null ? List.<GithubApiModels.Commit>of() : batch).stream()
                .map(c -> toCommitInfo(c, false))
                .toList();
        return new PageResult<>(items, page, perPage, hasNext(response.getHeaders()));
    }

    /** One commit with its change stats. ref may be an abbreviated sha. */
    public CommitInfo fetchCommit(String token, String owner, String repo, String sha) {
        GithubInputs.owner(owner);
        GithubInputs.repo(repo);
        GithubInputs.sha(sha);
        GithubApiModels.Commit c = get(token,
                u -> u.path("/repos/{owner}/{repo}/commits/{sha}").build(owner, repo, sha),
                GithubApiModels.Commit.class);
        return toCommitInfo(c, true);
    }

    /**
     * True when {@code baseSha} is part of the history of {@code headSha} (identical or an ancestor).
     * Note this is "reachable from the branch head", the same meaning as {@code git branch --contains}.
     */
    public boolean isAncestor(String token, String owner, String repo, String baseSha, String headSha) {
        String status = compare(token, owner, repo, baseSha, headSha).status();
        return "identical".equals(status) || "ahead".equals(status);
    }

    // ------------------------------------------------------------------
    // helpers
    // ------------------------------------------------------------------

    private GithubApiModels.Branch fetchBranch(String token, String owner, String repo, String branch) {
        GithubInputs.owner(owner);
        GithubInputs.repo(repo);
        GithubInputs.branch(branch);
        return get(token, u -> {
            // Branch names may contain '/', so every segment becomes its own encoded template variable.
            String[] segments = branch.split("/");
            Map<String, Object> vars = new HashMap<>();
            vars.put("owner", owner);
            vars.put("repo", repo);
            StringBuilder template = new StringBuilder("/repos/{owner}/{repo}/branches");
            for (int i = 0; i < segments.length; i++) {
                template.append("/{b").append(i).append('}');
                vars.put("b" + i, segments[i]);
            }
            return u.path(template.toString()).build(vars);
        }, GithubApiModels.Branch.class);
    }

    private GithubApiModels.Compare compare(String token, String owner, String repo, String base, String head) {
        return get(token,
                u -> u.path("/repos/{owner}/{repo}/compare/{base}...{head}")
                        .queryParam("per_page", 1)
                        .build(Map.of("owner", owner, "repo", repo, "base", base, "head", head)),
                GithubApiModels.Compare.class);
    }

    private static CommitInfo toCommitInfo(GithubApiModels.Commit c, boolean withStats) {
        GithubApiModels.CommitData data = c.commit();
        GithubApiModels.GitIdentity gitAuthor = data == null ? null : data.author();
        return new CommitInfo(
                c.sha(),
                data == null ? null : data.message(),
                gitAuthor == null ? null : gitAuthor.name(),
                c.author() == null ? null : c.author().login(),
                c.author() == null ? null : c.author().avatarUrl(),
                gitAuthor == null ? null : gitAuthor.date(),
                c.htmlUrl(),
                c.parents() == null ? List.of() : c.parents().stream().map(GithubApiModels.Ref::sha).toList(),
                withStats && c.stats() != null ? c.stats().additions() : null,
                withStats && c.stats() != null ? c.stats().deletions() : null,
                withStats && c.files() != null ? c.files().size() : null);
    }

    /** 404 (and 422 "no commit found") from GitHub means: missing, or not visible to this user. */
    private <T> T get(String token, Function<UriBuilder, URI> uri, Class<T> type) {
        try {
            return client.get().uri(uri).headers(h -> h.setBearerAuth(token)).retrieve().body(type);
        } catch (HttpClientErrorException.NotFound | HttpClientErrorException.UnprocessableEntity
                 | HttpClientErrorException.Conflict e) {
            throw notFound();
        }
    }

    private <T> T get(String token, Function<UriBuilder, URI> uri, ParameterizedTypeReference<T> type) {
        try {
            return client.get().uri(uri).headers(h -> h.setBearerAuth(token)).retrieve().body(type);
        } catch (HttpClientErrorException.NotFound | HttpClientErrorException.UnprocessableEntity e) {
            throw notFound();
        }
    }

    /** Like get(), but keeps the response headers (for pagination). A 409 is left to the caller. */
    private <T> ResponseEntity<T> getEntity(String token, Function<UriBuilder, URI> uri,
                                            ParameterizedTypeReference<T> type) {
        try {
            return client.get().uri(uri).headers(h -> h.setBearerAuth(token)).retrieve().toEntity(type);
        } catch (HttpClientErrorException.NotFound | HttpClientErrorException.UnprocessableEntity e) {
            throw notFound();
        }
    }

    /**
     * Checks whether any Link header entry advertises rel="next".
     * Handles quoted and unquoted relation values, multiple relation tokens,
     * and multiple Link header values.
     */
    private static boolean hasNext(HttpHeaders headers) {
        List<String> links = headers.get(HttpHeaders.LINK);

        if (links == null) {
            return false;
        }

        for (String link : links) {
            // GitHub's Link entries are comma-separated. Its generated URLs
            // do not contain commas.
            for (String entry : link.split(",")) {
                Matcher matcher = LINK_REL_PATTERN.matcher(entry);

                if (!matcher.find()) {
                    continue;
                }

                String relation = matcher.group(1) != null ? matcher.group(1)
                        : matcher.group(2) != null ? matcher.group(2)
                          : matcher.group(3);

                if (relation != null) {
                    for (String value : relation.trim().split("\\s+")) {
                        if ("next".equalsIgnoreCase(value)) {
                            return true;
                        }
                    }
                }
            }
        }

        return false;
    }

    private static <T> PageResult<T> emptyPage(int page, int perPage) {
        return new PageResult<>(List.of(), page, perPage, false);
    }

    private static ResourceNotFoundException notFound() {
        return new ResourceNotFoundException("Repository, branch or commit not found, or you do not have access to it.");
    }
}
