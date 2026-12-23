package com.trace.analysis.application;

import com.trace.analysis.api.dto.AnalysisRequest;
import com.trace.analysis.api.dto.AnalysisView;
import com.trace.analysis.infrastructure.persistence.AnalysisRepository;
import com.trace.analysis.infrastructure.ai.AiAnalysisClient;
import com.trace.auth.application.CredentialsService;
import com.trace.auth.application.UserService;
import com.trace.catalog.application.RepositorySyncService;
import com.trace.catalog.api.dto.SyncedRepo;
import com.trace.common.exception.InvalidRequestException;
import com.trace.common.exception.UnprocessableRequestException;
import com.trace.github.api.dto.CommitInfo;
import com.trace.github.api.dto.RepoDetails;
import com.trace.github.application.GithubService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.core.user.OAuth2User;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

class AnalysisServiceTest {

    private static final String SHA = "a".repeat(40);
    private static final String HEAD = "b".repeat(40);

    private GithubService github;
    private UserService users;
    private AnalysisRepository repo;
    private RepositorySyncService sync;
    private CredentialsService credentials;
    private AnalysisService service;
    private AiAnalysisClient ai;
    private final OAuth2User principal = mock(OAuth2User.class);
    private OAuth2AuthorizedClient client;

    @BeforeEach
    void setUp() {
        github = mock(GithubService.class);
        users = mock(UserService.class);
        repo = mock(AnalysisRepository.class);
        sync = mock(RepositorySyncService.class);
        credentials = mock(CredentialsService.class);
        ai = mock(AiAnalysisClient.class);
        service = new AnalysisService(github, users, credentials, sync, repo, ai);
        client = mock(OAuth2AuthorizedClient.class);
        when(client.getAccessToken()).thenReturn(new OAuth2AccessToken(
                OAuth2AccessToken.TokenType.BEARER, "tok", Instant.now(), Instant.now().plusSeconds(60)));
        RepoDetails details = mock(RepoDetails.class);
        when(github.fetchRepoDetails("tok", "octocat", "hello")).thenReturn(details);
        when(sync.syncOne(7L, details)).thenReturn(new SyncedRepo(5L, "octocat/hello", List.of("Java")));
        when(github.fetchBranchHeadSha("tok", "octocat", "hello", "main")).thenReturn(HEAD);
        when(github.fetchCommit("tok", "octocat", "hello", SHA)).thenReturn(commit());
        when(users.currentUserId(principal)).thenReturn(7L);
    }

    @Test
    void queuesAnalysisWhenCommitIsInBranchHistory() {
        when(github.isAncestor("tok", "octocat", "hello", SHA, HEAD)).thenReturn(true);
        when(repo.create(eq(7L), eq(5L), eq("main"), eq(SHA), any(), eq("key-1"))).thenReturn(42L);
        AnalysisView view = new AnalysisView(42, "octocat/hello", "main", SHA, null, "QUEUED", null, null,
                Instant.now(), null, null, List.of());
        when(repo.findById(42L, 7L)).thenReturn(Optional.of(view));

        AnalysisView result = service.request(principal, client,
                new AnalysisRequest("octocat/hello", "main", SHA), " key-1 ");

        assertThat(result.status()).isEqualTo("QUEUED");
        verify(users).saveCredentials(7L, client);
        verify(ai).trigger(42L, 5L, "octocat/hello", "main", SHA);
    }

    @Test
    void rejectsCommitThatIsNotOnTheBranch() {
        when(github.isAncestor("tok", "octocat", "hello", SHA, HEAD)).thenReturn(false);

        assertThatThrownBy(() -> service.request(principal, client,
                new AnalysisRequest("octocat/hello", "main", SHA), null))
                .isInstanceOf(UnprocessableRequestException.class);
        verify(repo, never()).create(anyLong(), anyLong(), any(), any(), any(), any());
    }

    @Test
    void rejectsMalformedRepository() {
        assertThatThrownBy(() -> service.request(principal, client,
                new AnalysisRequest("just-a-name", "main", SHA), null))
                .isInstanceOf(InvalidRequestException.class);
    }

    private static CommitInfo commit() {
        return new CommitInfo(SHA, "msg", "A", "a", null, Instant.parse("2024-01-01T00:00:00Z"),
                "u", List.of(), null, null, null);
    }

    @Test
    void revokedTokenDropsCredentialsAndFailsTheAnalysis() {
        service.failBecauseGithubAccessRevoked(42L, 7L);

        verify(credentials).invalidate(7L);
        verify(repo).markFailed(eq(42L), contains("Sign in with GitHub again"));
    }
}
