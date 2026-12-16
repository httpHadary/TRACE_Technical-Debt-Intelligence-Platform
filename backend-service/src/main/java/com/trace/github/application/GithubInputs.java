package com.trace.github.application;

import com.trace.common.exception.InvalidRequestException;

import java.util.regex.Pattern;

/** Validation of caller-supplied names before they are placed into GitHub API URLs. */
public final class GithubInputs {

    private static final Pattern NAME = Pattern.compile("[A-Za-z0-9_.-]{1,100}");
    private static final Pattern SHA = Pattern.compile("[0-9a-fA-F]{7,40}");
    private static final Pattern CONTROL = Pattern.compile("[\\p{Cntrl}\\\\ ~^:?*\\[]");

    private GithubInputs() {}

    public static String owner(String v) {
        return name(v, "owner");
    }

    public static String repo(String v) {
        return name(v, "repository name");
    }

    private static String name(String v, String what) {
        if (v == null || !NAME.matcher(v).matches() || v.equals(".") || v.equals("..")) {
            throw new InvalidRequestException("Invalid " + what + ".");
        }
        return v;
    }

    public static String sha(String v) {
        if (v == null || !SHA.matcher(v.trim()).matches()) {
            throw new InvalidRequestException("commitSha must be 7 to 40 hexadecimal characters.");
        }
        return v.trim().toLowerCase();
    }

    /** Git ref-name rules, reduced to what matters for safe URL building. */
    public static String branch(String v) {
        if (v == null || v.isBlank() || v.length() > 255 || CONTROL.matcher(v).find()
                || v.contains("..") || v.contains("@{") || v.endsWith(".lock")) {
            throw new InvalidRequestException("Invalid branch name.");
        }
        for (String segment : v.split("/", -1)) {
            if (segment.isEmpty() || segment.equals(".")) {
                throw new InvalidRequestException("Invalid branch name.");
            }
        }
        return v;
    }

    public static int page(int v) {
        if (v < 1) throw new InvalidRequestException("page must be at least 1.");
        return v;
    }

    public static int perPage(int v) {
        if (v < 1 || v > 100) throw new InvalidRequestException("perPage must be between 1 and 100.");
        return v;
    }
}
