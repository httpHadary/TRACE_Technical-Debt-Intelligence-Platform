package com.trace.github.infrastructure.client.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.time.Instant;
import java.util.List;

/** Minimal projections of GitHub REST responses; only what this service reads. */
public final class GithubApiModels {

    private GithubApiModels() {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Org(long id, String login, String description, @JsonProperty("avatar_url") String avatarUrl) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Branch(String name, @JsonProperty("protected") boolean isProtected, Ref commit) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Ref(String sha) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Commit(String sha, @JsonProperty("html_url") String htmlUrl, CommitData commit,
                         Person author, List<Ref> parents, Stats stats, List<FileChange> files) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record CommitData(String message, GitIdentity author) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record GitIdentity(String name, Instant date) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Person(String login, @JsonProperty("avatar_url") String avatarUrl) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Stats(int additions, int deletions, int total) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record FileChange(String filename) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Compare(String status, @JsonProperty("ahead_by") int aheadBy,
                          @JsonProperty("behind_by") int behindBy) {}
}
