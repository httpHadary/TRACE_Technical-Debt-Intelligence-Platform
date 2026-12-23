package com.trace.github.application;

import com.trace.common.exception.InvalidRequestException;
import com.trace.common.exception.ResourceNotFoundException;
import com.trace.github.api.dto.CommitInfo;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class GithubExplorerServiceTest {

    private static final String BASE = "https://api.github.com";
    private MockRestServiceServer server;
    private GithubService service;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder().baseUrl(BASE);
        server = MockRestServiceServer.bindTo(builder).build();
        service = new GithubService(builder.build(), 50);
    }

    @Test
    void branchWithSlashIsSentAsSeparateEncodedSegments() {
        server.expect(requestTo(BASE + "/repos/octocat/hello/branches/feature/login"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("Authorization", "Bearer tok"))
                .andRespond(withSuccess("{\"name\":\"feature/login\",\"protected\":false,\"commit\":{\"sha\":\"abc\"}}",
                        MediaType.APPLICATION_JSON));

        assertThat(service.fetchBranchHeadSha("tok", "octocat", "hello", "feature/login")).isEqualTo("abc");
        server.verify();
    }

    @Test
    void commitStatsAndFilesAreMapped() {
        server.expect(requestTo(BASE + "/repos/octocat/hello/commits/abc1234"))
                .andRespond(withSuccess("""
                        {"sha":"abc1234def","html_url":"https://github.com/octocat/hello/commit/abc1234def",
                         "commit":{"message":"fix","author":{"name":"Octo","date":"2024-01-02T03:04:05Z"}},
                         "author":{"login":"octocat","avatar_url":"u"},
                         "parents":[{"sha":"p1"}],
                         "stats":{"additions":3,"deletions":1,"total":4},
                         "files":[{"filename":"a"},{"filename":"b"}]}
                        """, MediaType.APPLICATION_JSON));

        CommitInfo c = service.fetchCommit("t", "octocat", "hello", "abc1234");

        assertThat(c.sha()).isEqualTo("abc1234def");
        assertThat(c.authorLogin()).isEqualTo("octocat");
        assertThat(c.parents()).containsExactly("p1");
        assertThat(c.additions()).isEqualTo(3);
        assertThat(c.filesChanged()).isEqualTo(2);
    }

    @Test
    void ancestorMeansIdenticalOrAhead() {
        server.expect(requestTo(BASE + "/repos/o/r/compare/aaa...bbb?per_page=1"))
                .andRespond(withSuccess("{\"status\":\"ahead\",\"ahead_by\":2,\"behind_by\":0}", MediaType.APPLICATION_JSON));
        server.expect(requestTo(BASE + "/repos/o/r/compare/ccc...bbb?per_page=1"))
                .andRespond(withSuccess("{\"status\":\"diverged\",\"ahead_by\":2,\"behind_by\":1}", MediaType.APPLICATION_JSON));

        assertThat(service.isAncestor("t", "o", "r", "aaa", "bbb")).isTrue();
        assertThat(service.isAncestor("t", "o", "r", "ccc", "bbb")).isFalse();
    }

    @Test
    void githubNotFoundBecomesResourceNotFound() {
        server.expect(requestTo(BASE + "/repos/o/missing"))
                .andRespond(withStatus(HttpStatus.NOT_FOUND));

        assertThatThrownBy(() -> service.fetchRepo("t", "o", "missing"))
                .isInstanceOf(ResourceNotFoundException.class);
    }

    @Test
    void rejectsPathTraversalAndBadShas() {
        assertThatThrownBy(() -> service.fetchRepo("t", "..", "x")).isInstanceOf(InvalidRequestException.class);
        assertThatThrownBy(() -> service.fetchCommit("t", "o", "r", "not-a-sha")).isInstanceOf(InvalidRequestException.class);
        assertThatThrownBy(() -> service.fetchCommits("t", "o", "r", "a/../b", 1, 30)).isInstanceOf(InvalidRequestException.class);
        assertThatThrownBy(() -> service.fetchBranches("t", "o", "r", 1, 500)).isInstanceOf(InvalidRequestException.class);
    }

    @Test
    void emptyRepositoryYieldsEmptyPagesInsteadOfAnError() {
        server.expect(requestTo(BASE + "/repos/o/empty/branches?per_page=30&page=1"))
                .andRespond(withStatus(HttpStatus.CONFLICT));
        server.expect(requestTo(BASE + "/repos/o/empty/commits?sha=main&per_page=30&page=1"))
                .andRespond(withStatus(HttpStatus.CONFLICT));

        assertThat(service.fetchBranches("t", "o", "empty", 1, 30).items()).isEmpty();
        assertThat(service.fetchCommits("t", "o", "empty", "main", 1, 30).items()).isEmpty();
    }

    @Test
    void hasNextFollowsTheLinkHeaderNotThePageSize() {
        String one = "[{\"name\":\"main\",\"protected\":false,\"commit\":{\"sha\":\"a\"}}]";
        server.expect(requestTo(BASE + "/repos/o/r/branches?per_page=1&page=1"))
                .andRespond(withSuccess(one, MediaType.APPLICATION_JSON)
                        .header("Link", "<https://api.github.com/x?page=2>; rel=\"next\", <https://api.github.com/x?page=2>; rel=\"last\""));
        server.expect(requestTo(BASE + "/repos/o/r/branches?per_page=1&page=2"))
                .andRespond(withSuccess(one, MediaType.APPLICATION_JSON)
                        .header("Link", "<https://api.github.com/x?page=1>; rel=\"prev\""));

        assertThat(service.fetchBranches("t", "o", "r", 1, 1).hasNext()).isTrue();
        assertThat(service.fetchBranches("t", "o", "r", 2, 1).hasNext()).isFalse(); // full page, but last
    }
}
