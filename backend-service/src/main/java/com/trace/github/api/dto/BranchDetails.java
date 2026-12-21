package com.trace.github.api.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

/** aheadOfDefault/behindDefault are null for the default branch itself. */
public record BranchDetails(String repository, String name, @JsonProperty("isProtected") boolean isProtected,
                            @JsonProperty("isDefault") boolean isDefault,
                            String defaultBranch, CommitInfo head, Integer aheadOfDefault,
                            Integer behindDefault, List<CommitInfo> recentCommits) {}
