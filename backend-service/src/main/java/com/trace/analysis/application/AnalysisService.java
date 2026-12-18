package com.trace.analysis.application;

import com.trace.analysis.infrastructure.persistence.AnalysisRepository;
import com.trace.analysis.infrastructure.ai.AiAnalysisClient;
import com.trace.analysis.api.dto.AnalysisRequest;
import com.trace.analysis.api.dto.AnalysisView;
import com.trace.auth.application.UserService;
import com.trace.auth.application.CredentialsService;
import com.trace.catalog.application.RepositorySyncService;
import com.trace.common.exception.InvalidRequestException;
import com.trace.common.exception.ResourceNotFoundException;
import com.trace.common.exception.UnprocessableRequestException;
import com.trace.github.api.dto.CommitInfo;
import com.trace.github.api.dto.RepoDetails;
import com.trace.github.application.GithubInputs;
import com.trace.github.application.GithubService;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AnalysisService {

    private static final int MAX_KEY_LENGTH = 200;

    private final GithubService github;
    private final UserService users;
    private final CredentialsService credentials;
    private final RepositorySyncService sync;
    private final AnalysisRepository analyses;
    private final AiAnalysisClient ai;

    public AnalysisService(GithubService github, UserService users, CredentialsService credentials,
                           RepositorySyncService sync, AnalysisRepository analyses, AiAnalysisClient ai) {
        this.github = github;
        this.users = users;
        this.credentials = credentials;
        this.sync = sync;
        this.analyses = analyses;
        this.ai = ai;
    }

    /**
     * Validates the (repo, branch, commit) selection against GitHub using the caller's own token, then
     * records a QUEUED analysis. GitHub enforces access: a repo the user cannot see yields 404.
     */
    public AnalysisView request(OAuth2User principal, OAuth2AuthorizedClient client,
                                AnalysisRequest req, String idempotencyKey) {
        if (req == null) throw new InvalidRequestException("Request body is required.");

        String[] parts = req.repository() == null ? new String[0] : req.repository().split("/", -1);
        if (parts.length != 2) throw new InvalidRequestException("repository must be \"owner/name\".");
        String owner = GithubInputs.owner(parts[0]);
        String name = GithubInputs.repo(parts[1]);
        String branch = GithubInputs.branch(req.branch());
        String sha = GithubInputs.sha(req.commitSha());
        String key = normalizeKey(idempotencyKey);
        String token = client.getAccessToken().getTokenValue();

        RepoDetails repo = github.fetchRepoDetails(token, owner, name);
        String headSha = github.fetchBranchHeadSha(token, owner, name, branch);
        CommitInfo commit = github.fetchCommit(token, owner, name, sha);

        boolean onBranch = commit.sha().equalsIgnoreCase(headSha)
                || github.isAncestor(token, owner, name, commit.sha(), headSha);
        if (!onBranch) {
            throw new UnprocessableRequestException(
                    "Commit " + commit.sha().substring(0, 7) + " is not part of the history of the selected branch.");
        }

        long userId = users.currentUserId(principal);
        users.saveCredentials(userId, client); // keeps the stored token fresh for the background pipeline
        long repositoryId = sync.syncOne(userId, repo).repositoryId(); // repo row, access link, languages
        long id = analyses.create(userId, repositoryId, branch, commit.sha(), commit.date(), key);
        AnalysisView view = analyses.findById(id, userId).orElseThrow();
        try {
            ai.trigger(id, repositoryId, owner + "/" + name, branch, commit.sha());
        } catch (RestClientException ex) {
            analyses.markFailed(id, "AI service is unavailable. Retry the analysis later.");
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                    "AI service is unavailable. Retry the analysis later.", ex);
        }
        return view;
    }

    public AnalysisView get(OAuth2User principal, long analysisId) {
        long userId = users.currentUserId(principal);
        return analyses.findById(analysisId, userId)
                .orElseThrow(() -> new ResourceNotFoundException("Analysis not found."));
    }

    private static String normalizeKey(String key) {
        if (key == null || key.isBlank()) return null;
        String k = key.trim();
        if (k.length() > MAX_KEY_LENGTH) throw new InvalidRequestException("Idempotency-Key is too long.");
        return k;
    }

    /**
     * For the pipeline: GitHub answered 401 while an analysis was running. Drops the stored (now useless)
     * credentials and fails the analysis with a message the user can act on.
     */
    public void failBecauseGithubAccessRevoked(long analysisId, long userId) {
        credentials.invalidate(userId);
        analyses.markFailed(analysisId,
                "GitHub access was revoked or expired. Sign in with GitHub again and re-run the analysis.");
    }
}
