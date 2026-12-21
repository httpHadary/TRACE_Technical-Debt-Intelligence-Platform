package com.trace.common.exception;

/** The requested resource does not exist, or the caller is not allowed to know that it does. */
public class ResourceNotFoundException extends RuntimeException {
    public ResourceNotFoundException(String message) {
        super(message);
    }
}
