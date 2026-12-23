package com.trace.github.api.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.time.Instant;
import java.util.List;

/** Subset of the fields GitHub returns from GET /user/repos and GET /repos/{owner}/{repo}. */
@JsonIgnoreProperties(ignoreUnknown = true)
public record GithubRepo(
        long id,
        String name,
        @JsonProperty("full_name") String fullName,
        String description,
        @JsonProperty("html_url") String htmlUrl,
        @JsonProperty("clone_url") String cloneUrl,
        @JsonProperty("ssh_url") String sshUrl,
        @JsonProperty("private") Boolean isPrivate,
        Boolean fork,
        Boolean archived,
        String language,
        List<String> topics,
        @JsonProperty("stargazers_count") Integer stars,
        @JsonProperty("forks_count") Integer forks,
        @JsonProperty("open_issues_count") Integer openIssues,
        @JsonProperty("default_branch") String defaultBranch,
        String visibility,
        @JsonProperty("created_at") Instant createdAt,
        @JsonProperty("updated_at") Instant updatedAt,
        @JsonProperty("pushed_at") Instant pushedAt,
        Owner owner,
        Permissions permissions
) {
    /** Convenience constructor for callers that have no permissions information. */
    public GithubRepo(long id, String name, String fullName, String description, String htmlUrl,
                      String cloneUrl, String sshUrl, Boolean isPrivate, Boolean fork, Boolean archived,
                      String language, List<String> topics, Integer stars, Integer forks, Integer openIssues,
                      String defaultBranch, String visibility, Instant createdAt, Instant updatedAt,
                      Instant pushedAt, Owner owner) {
        this(id, name, fullName, description, htmlUrl, cloneUrl, sshUrl, isPrivate, fork, archived, language,
                topics, stars, forks, openIssues, defaultBranch, visibility, createdAt, updatedAt, pushedAt,
                owner, null);
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Owner(Long id, String login, @JsonProperty("html_url") String htmlUrl, String type) {
        public Owner(String login, String htmlUrl) {
            this(null, login, htmlUrl, null);
        }
    }

    /** The signed-in user's rights on the repo. */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Permissions(Boolean admin, Boolean push, Boolean pull) {}
}
