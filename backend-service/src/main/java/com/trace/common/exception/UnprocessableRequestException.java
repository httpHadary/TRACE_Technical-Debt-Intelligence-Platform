package com.trace.common.exception;

/** The request is well-formed but cannot be honoured (e.g. commit is not on the branch). Maps to 422. */
public class UnprocessableRequestException extends RuntimeException {
    public UnprocessableRequestException(String message) {
        super(message);
    }
}
