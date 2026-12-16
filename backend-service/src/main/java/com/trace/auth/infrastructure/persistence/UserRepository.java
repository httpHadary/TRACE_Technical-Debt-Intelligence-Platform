package com.trace.auth.infrastructure.persistence;

import com.trace.auth.infrastructure.security.TokenCipher;
import com.trace.auth.domain.StoredCredentials;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

import java.sql.Types;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Optional;

/** Persistence for users and their (encrypted) GitHub credentials. */
@Repository
public class UserRepository {

    private final JdbcClient jdbc;
    private final TokenCipher cipher;

    public UserRepository(JdbcClient jdbc, TokenCipher cipher) {
        this.jdbc = jdbc;
        this.cipher = cipher;
    }

    public Optional<Long> findUserId(long githubId) {
        return jdbc.sql("SELECT user_id FROM users WHERE github_id = :githubId")
                .param("githubId", githubId)
                .query(Long.class)
                .optional();
    }

    /** Creates the user on first sign-in, refreshes the GitHub profile fields on every later one. */
    public long upsertOnLogin(long githubId, String username, String fullName,
                              String profileUrl, String email, String avatarUrl) {
        return jdbc.sql("""
                        INSERT INTO users (github_id, github_username, github_full_name,
                                           github_profile_url, email, avatar_url, last_login_at)
                        VALUES (:githubId, :username, :fullName, :profileUrl, :email, :avatarUrl, now())
                        ON CONFLICT (github_id) DO UPDATE SET
                            github_username    = EXCLUDED.github_username,
                            github_full_name   = EXCLUDED.github_full_name,
                            github_profile_url = EXCLUDED.github_profile_url,
                            email              = COALESCE(EXCLUDED.email, users.email),
                            avatar_url         = EXCLUDED.avatar_url,
                            last_login_at      = now()
                        RETURNING user_id
                        """)
                .param("githubId", githubId)
                .param("username", username, Types.VARCHAR)
                .param("fullName", fullName, Types.VARCHAR)
                .param("profileUrl", profileUrl, Types.VARCHAR)
                .param("email", email, Types.VARCHAR)
                .param("avatarUrl", avatarUrl, Types.VARCHAR)
                .query(Long.class)
                .single();
    }

    public void saveCredentials(long userId, String accessToken, String refreshToken, Instant expiresAt) {
        jdbc.sql("""
                        INSERT INTO github_credentials (user_id, access_token_enc, refresh_token_enc, expires_at, updated_at)
                        VALUES (:userId, :access, :refresh, :expiresAt, now())
                        ON CONFLICT (user_id) DO UPDATE SET
                            access_token_enc  = EXCLUDED.access_token_enc,
                            refresh_token_enc = EXCLUDED.refresh_token_enc,
                            expires_at        = EXCLUDED.expires_at,
                            updated_at        = now()
                        """)
                .param("userId", userId)
                .param("access", cipher.encrypt(accessToken), Types.BINARY)
                .param("refresh", refreshToken == null ? null : cipher.encrypt(refreshToken), Types.BINARY)
                .param("expiresAt",
                        expiresAt == null ? null : OffsetDateTime.ofInstant(expiresAt, ZoneOffset.UTC),
                        Types.TIMESTAMP_WITH_TIMEZONE)
                .update();
    }

    /** Decrypted credentials, for server-side use only (never return these from an API). */
    public Optional<StoredCredentials> findCredentials(long userId) {
        return jdbc.sql("""
                        SELECT access_token_enc, refresh_token_enc, expires_at
                        FROM github_credentials WHERE user_id = :userId
                        """)
                .param("userId", userId)
                .query((rs, n) -> {
                    byte[] refresh = rs.getBytes("refresh_token_enc");
                    OffsetDateTime expires = rs.getObject("expires_at", OffsetDateTime.class);
                    return new StoredCredentials(
                            cipher.decrypt(rs.getBytes("access_token_enc")),
                            refresh == null ? null : cipher.decrypt(refresh),
                            expires == null ? null : expires.toInstant());
                })
                .optional();
    }

    public void deleteCredentials(long userId) {
        jdbc.sql("DELETE FROM github_credentials WHERE user_id = :userId").param("userId", userId).update();
    }
}
