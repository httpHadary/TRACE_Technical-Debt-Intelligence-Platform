package com.trace.auth.application;

import com.trace.auth.domain.exception.CredentialsUnavailableException;
import com.trace.auth.domain.StoredCredentials;
import com.trace.auth.infrastructure.persistence.UserRepository;
import org.springframework.stereotype.Service;

import java.time.Instant;

/** Server-side access to a user's stored GitHub token, for background work that has no HTTP session. */
@Service
public class CredentialsService {

    private final UserRepository users;

    public CredentialsService(UserRepository users) {
        this.users = users;
    }

    /**
     * @throws CredentialsUnavailableException if there is no stored token or it has expired. GitHub OAuth-app
     *         tokens normally do not expire; refresh-token rotation is not implemented.
     */
    public String requireAccessToken(long userId) {
        StoredCredentials c = users.findCredentials(userId)
                .orElseThrow(() -> new CredentialsUnavailableException("No GitHub credentials stored for this user."));
        if (c.expiresAt() != null && c.expiresAt().isBefore(Instant.now())) {
            throw new CredentialsUnavailableException("The stored GitHub token has expired.");
        }
        return c.accessToken();
    }

    /** Call when GitHub answers 401 for the stored token: removes it so it is never retried. */
    public void invalidate(long userId) {
        users.deleteCredentials(userId);
    }
}
