package com.trace.github.api;

import com.trace.github.api.dto.*;
import com.trace.github.application.GithubService;
import com.trace.github.application.CompleteRepositorySnapshot;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class GithubController {

    private final GithubService githubService;

    public GithubController(GithubService githubService) {
        this.githubService = githubService;
    }

    /**
     * All repos the user can access (own, collaborator, organisation). Pass ?owner=login to narrow the
     * list to one account or organisation.
     */
    @GetMapping("/repos")
    public List<GithubRepo> repos(@RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client, @RequestParam(required = false) String owner) {
        CompleteRepositorySnapshot snapshot =
                githubService.fetchAllRepos(client.getAccessToken().getTokenValue());
        List<GithubRepo> all = snapshot.repositories();

        if (owner == null || owner.isBlank()) return all;
        return all.stream()
                .filter(r -> r.owner() != null && owner.equalsIgnoreCase(r.owner().login()))
                .toList();
    }

    /** Organisations the user belongs to; use their login as the ?owner= filter above. */
    @GetMapping("/orgs")
    public List<OrgSummary> orgs(@RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client) {
        return githubService.fetchOrgs(token(client));
    }

    @GetMapping("/repos/{owner}/{repo}")
    public RepoDetails repo(@RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client,
                            @PathVariable String owner, @PathVariable String repo) {
        return githubService.fetchRepoDetails(token(client), owner, repo);
    }

    @GetMapping("/repos/{owner}/{repo}/branches")
    public PageResult<BranchSummary> branches(@RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client,
                                              @PathVariable String owner, @PathVariable String repo,
                                              @RequestParam(defaultValue = "1") int page,
                                              @RequestParam(defaultValue = "30") int perPage) {
        return githubService.fetchBranches(token(client), owner, repo, page, perPage);
    }

    /** Branch name is a query parameter because names may contain '/'. */
    @GetMapping("/repos/{owner}/{repo}/branch")
    public BranchDetails branch(@RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client,
                                @PathVariable String owner, @PathVariable String repo,
                                @RequestParam String name) {
        return githubService.fetchBranchDetails(token(client), owner, repo, name);
    }

    @GetMapping("/repos/{owner}/{repo}/commits")
    public PageResult<CommitInfo> commits(@RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client,
                                          @PathVariable String owner, @PathVariable String repo,
                                          @RequestParam String branch,
                                          @RequestParam(defaultValue = "1") int page,
                                          @RequestParam(defaultValue = "30") int perPage) {
        return githubService.fetchCommits(token(client), owner, repo, branch, page, perPage);
    }

    @GetMapping("/repos/{owner}/{repo}/commits/{sha}")
    public CommitInfo commit(@RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client,
                             @PathVariable String owner, @PathVariable String repo, @PathVariable String sha) {
        return githubService.fetchCommit(token(client), owner, repo, sha);
    }

    private static String token(OAuth2AuthorizedClient client) {
        return client.getAccessToken().getTokenValue();
    }
}
