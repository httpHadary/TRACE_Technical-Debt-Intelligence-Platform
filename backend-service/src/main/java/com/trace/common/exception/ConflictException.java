package com.trace.common.exception;

/** The request conflicts with existing state (e.g. an Idempotency-Key reused for a different request). Maps to 409. */
public class ConflictException extends RuntimeException {
    public ConflictException(String message) {
        super(message);
    }
}
