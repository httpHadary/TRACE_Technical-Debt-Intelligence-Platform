package com.trace.auth.domain;

import java.time.Instant;

/** Decrypted GitHub credentials. toString is redacted so tokens cannot leak into logs. */
public record StoredCredentials(String accessToken, String refreshToken, Instant expiresAt) {
    @Override
    public String toString() {
        return "StoredCredentials[redacted]";
    }
}
