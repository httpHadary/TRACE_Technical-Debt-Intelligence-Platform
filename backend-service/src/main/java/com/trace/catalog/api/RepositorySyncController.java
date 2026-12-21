package com.trace.catalog.api;

import com.trace.auth.application.UserService;
import com.trace.catalog.application.RepositorySyncService;
import com.trace.catalog.api.dto.SyncResult;
import com.trace.catalog.api.dto.SyncedRepo;
import com.trace.github.application.GithubService;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/repos")
public class RepositorySyncController {

    private final GithubService github;
    private final UserService users;
    private final RepositorySyncService sync;

    public RepositorySyncController(GithubService github, UserService users, RepositorySyncService sync) {
        this.github = github;
        this.users = users;
        this.sync = sync;
    }

    /** Mirror every repo the user can access into the database. */
    @PostMapping("/sync")
    public SyncResult syncAll(@AuthenticationPrincipal OAuth2User user, @RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client) {
        var snapshot = github.fetchAllRepos(client.getAccessToken().getTokenValue());
        return sync.syncAll(users.currentUserId(user), snapshot);
    }

    /** Mirror one repo plus its language breakdown. */
    @PostMapping("/{owner}/{repo}/sync")
    public SyncedRepo syncOne(@AuthenticationPrincipal OAuth2User user,
                              @RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client,
                              @PathVariable String owner, @PathVariable String repo) {
        var details = github.fetchRepoDetails(client.getAccessToken().getTokenValue(), owner, repo);
        return sync.syncOne(users.currentUserId(user), details);
    }
}
