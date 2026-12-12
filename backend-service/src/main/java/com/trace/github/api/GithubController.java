package com.trace.github.api;

import com.trace.github.api.dto.GithubRepo;
import com.trace.github.application.GithubService;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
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

    /** All repos on the authenticated GitHub account, with details and URLs. */
    @GetMapping("/repos")
    public List<GithubRepo> repos(@RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client) {
        return githubService.fetchAllRepos(client.getAccessToken().getTokenValue());
    }
}
