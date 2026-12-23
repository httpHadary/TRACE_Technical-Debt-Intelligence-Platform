package com.trace.auth.domain.exception;

/** No usable GitHub token is stored for the user (never stored, expired, or invalidated after a revoke). */
public class CredentialsUnavailableException extends RuntimeException {
    public CredentialsUnavailableException(String message) {
        super(message);
    }
}
