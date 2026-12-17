package com.trace.auth.application;

import com.trace.auth.infrastructure.persistence.UserRepository;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.stereotype.Service;

import java.util.Map;

@Service
public class UserService {

    private final UserRepository users;

    public UserService(UserRepository users) {
        this.users = users;
    }

    /** Called on every successful GitHub login: creates or refreshes the local user row. */
    public long registerLogin(OAuth2User principal) {
        Map<String, Object> a = principal.getAttributes();
        return users.upsertOnLogin(
                githubId(principal),
                str(a.get("login")),
                str(a.get("name")),
                str(a.get("html_url")),
                str(a.get("email")),
                str(a.get("avatar_url")));
    }

    /**
     * The internal id of the signed-in user. Sessions that predate the user table (or a failed login
     * hook) are healed here by creating the row on demand.
     */
    public long currentUserId(OAuth2User principal) {
        return users.findUserId(githubId(principal)).orElseGet(() -> registerLogin(principal));
    }

    /** Stores the user's current GitHub token (encrypted) so background analysis can use it later. */
    public void saveCredentials(long userId, OAuth2AuthorizedClient client) {
        users.saveCredentials(
                userId,
                client.getAccessToken().getTokenValue(),
                client.getRefreshToken() == null ? null : client.getRefreshToken().getTokenValue(),
                client.getAccessToken().getExpiresAt());
    }

    private static long githubId(OAuth2User principal) {
        if (principal.getAttributes().get("id") instanceof Number n) {
            return n.longValue();
        }
        throw new IllegalStateException("GitHub profile has no numeric id");
    }

    private static String str(Object v) {
        return v == null ? null : v.toString();
    }
}
