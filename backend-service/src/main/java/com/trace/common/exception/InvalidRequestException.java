package com.trace.common.exception;

/** The request itself is malformed (bad name, bad sha, bad paging values...). Maps to 400. */
public class InvalidRequestException extends RuntimeException {
    public InvalidRequestException(String message) {
        super(message);
    }
}
