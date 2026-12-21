package com.trace;

import com.jayway.jsonpath.JsonPath;
import com.sun.net.httpserver.HttpServer;
import com.trace.auth.infrastructure.security.oauth.LoginSuccessHandler;
import com.trace.auth.infrastructure.persistence.UserRepository;
import com.trace.catalog.application.RepositorySyncService;
import com.trace.github.api.dto.GithubRepo;
import com.trace.github.application.CompleteRepositorySnapshot;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.util.UriComponentsBuilder;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Map;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.dao.DataIntegrityViolationException;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oauth2Client;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.assertj.core.api.Assertions.assertThatThrownBy;


/**
 * Whole backend workflow against a real Postgres and a fake GitHub (JDK HttpServer):
 * login persistence -> account -> repo browsing (read-only) -> sync -> branch/commit info ->
 * analysis request (idempotency, validation, ownership).
 * Real GitHub OAuth redirects are not exercised; the login success hook is invoked directly.
 */
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class WorkflowIntegrationTest {

    private static final String HEAD = "2".repeat(40);
    private static final String COMMIT_A = "1".repeat(40);      // on main
    private static final String COMMIT_B = "4".repeat(40);      // also on main
    private static final String COMMIT_OFF = "3".repeat(40);    // not on main

    private static final String REPO_JSON = """
            {"id":1001,"name":"hello","full_name":"octocat/hello","description":"demo",
             "html_url":"https://github.com/octocat/hello","clone_url":"https://github.com/octocat/hello.git",
             "ssh_url":"git@github.com:octocat/hello.git","private":true,"fork":false,"archived":false,
             "language":"Java","topics":[],"stargazers_count":1,"forks_count":0,"open_issues_count":0,
             "default_branch":"main","visibility":"private","created_at":"2024-01-01T00:00:00Z",
             "updated_at":"2024-01-01T00:00:00Z","pushed_at":"2024-01-01T00:00:00Z",
             "owner":{"id":583231,"login":"octocat","html_url":"https://github.com/octocat","type":"User"},
             "permissions":{"admin":true,"push":true,"pull":true}}""";

    @Container
    static final PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:17-alpine")
            .withDatabaseName("trace_test").withUsername("trace_test").withPassword("trace_test");

    static HttpServer githubServer;
    static HttpServer aiServer;

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry registry) throws IOException {
        githubServer = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        githubServer.createContext("/", exchange -> {
            String path = exchange.getRequestURI().getPath();
            String method = exchange.getRequestMethod();

            String body;
            int status;

            // OAuth authorization-code exchange.
            if (method.equals("POST") && path.equals("/login/oauth/access_token")) {
                exchange.getRequestBody().readAllBytes();

                body = """
                {
                  "access_token": "gho_mock_oauth_token",
                  "token_type": "Bearer",
                  "scope": "read:user,read:org,repo"
                }
                """;
                status = 200;

                // OAuth user-info request.
            } else if (method.equals("GET") && path.equals("/user")
                    && exchange.getRequestHeaders().getFirst("Authorization") != null) {

                body = """
                {
                           "id": 777001,
                           "login": "oauth-callback-user",
                           "name": "OAuth Callback User",
                           "html_url": "https://github.com/oauth-callback-user",
                           "avatar_url": "https://avatars/oauth-callback-user"
                }
                """;
                status = 200;

                // Existing GitHub API routes.
            } else if (exchange.getRequestHeaders().getFirst("Authorization") != null) {
                body = route(path);
                status = body == null ? 404 : 200;

            } else {
                body = "{\"message\":\"Not Found\"}";
                status = 404;
            }

            byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(status, bytes.length);
            exchange.getResponseBody().write(bytes);
            exchange.close();
        });
        String githubBaseUrl = "http://127.0.0.1:" + githubServer.getAddress().getPort();

        githubServer.start();

        aiServer = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);

        aiServer.createContext("/internal/analyses", exchange -> {
            if ("POST".equals(exchange.getRequestMethod())) {
                exchange.getRequestBody().readAllBytes();
                exchange.sendResponseHeaders(202, -1);
            } else {
                exchange.sendResponseHeaders(405, -1);
            }

            exchange.close();
        });

        aiServer.start();

        registry.add("github.api.base-url", () -> "http://127.0.0.1:" + githubServer.getAddress().getPort());
        registry.add(
                "trace.ai-service.url",
                () -> "http://127.0.0.1:" + aiServer.getAddress().getPort()
        );
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.security.oauth2.client.registration.github.client-id", () -> "test-client-id");
        registry.add("spring.security.oauth2.client.registration.github.client-secret", () -> "test-client-secret");
        registry.add("spring.security.oauth2.client.provider.github.authorization-uri", () -> githubBaseUrl + "/login/oauth/authorize");
        registry.add("spring.security.oauth2.client.provider.github.token-uri", () -> githubBaseUrl + "/login/oauth/access_token");
        registry.add("spring.security.oauth2.client.provider.github.user-info-uri", () -> githubBaseUrl + "/user");
        registry.add("spring.security.oauth2.client.provider.github.user-name-attribute", () -> "id");
    }

    @AfterAll
    static void stopServers() {
        if (githubServer != null) {
            githubServer.stop(0);
        }

        if (aiServer != null) {
            aiServer.stop(0);
        }
    }

    private static String route(String path) {
        String repo = "/repos/octocat/hello";
        if (path.equals("/user/repos")) return "[" + REPO_JSON + "]";
        if (path.equals(repo)) return REPO_JSON;
        if (path.equals(repo + "/languages")) return "{\"Java\":1000,\"SQL\":10}";
        if (path.equals(repo + "/branches"))
            return "[{\"name\":\"main\",\"protected\":true,\"commit\":{\"sha\":\"" + HEAD + "\"}}]";
        if (path.equals(repo + "/branches/main"))
            return "{\"name\":\"main\",\"protected\":true,\"commit\":{\"sha\":\"" + HEAD + "\"}}";
        if (path.equals(repo + "/commits")) return "[" + commit(HEAD, false) + "]";
        if (path.startsWith(repo + "/commits/")) return commit(path.substring((repo + "/commits/").length()), true);
        if (path.startsWith(repo + "/compare/")) {
            String basehead = path.substring((repo + "/compare/").length());
            String status = basehead.startsWith("3") ? "diverged" : "ahead";
            return "{\"status\":\"" + status + "\",\"ahead_by\":1,\"behind_by\":0}";
        }
        return null;
    }

    private static String commit(String sha, boolean withStats) {
        return "{\"sha\":\"" + sha + "\",\"html_url\":\"https://github.com/octocat/hello/commit/" + sha + "\","
                + "\"commit\":{\"message\":\"msg\",\"author\":{\"name\":\"Octo\",\"date\":\"2024-02-03T04:05:06Z\"}},"
                + "\"author\":{\"login\":\"octocat\",\"avatar_url\":\"a\"},\"parents\":[]"
                + (withStats ? ",\"stats\":{\"additions\":2,\"deletions\":1,\"total\":3},\"files\":[{\"filename\":\"A.java\"}]" : "")
                + "}";
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired UserRepository userRepository;
    @Autowired RepositorySyncService repositorySyncService;
    @Autowired LoginSuccessHandler loginSuccessHandler;
    @Autowired OAuth2AuthorizedClientRepository authorizedClients;
    @Autowired ClientRegistrationRepository registrations;

    private static RequestPostProcessor octocat() {
        return signedIn(583231, "octocat");
    }

    private static RequestPostProcessor signedIn(long id, String login) {
        OAuth2AccessToken token = new OAuth2AccessToken(OAuth2AccessToken.TokenType.BEARER, "gho_test",
                Instant.now(), Instant.now().plusSeconds(3600));
        return request -> {
            request = oauth2Login().attributes(a -> {
                a.put("id", id);
                a.put("login", login);
                a.put("name", "The " + login);
                a.put("avatar_url", "https://avatars/" + login);
                a.put("html_url", "https://github.com/" + login);
            }).postProcessRequest(request);
            return oauth2Client("github").accessToken(token).postProcessRequest(request);
        };
    }

    private long count(String table) {
        Long n = jdbc.queryForObject("SELECT count(*) FROM " + table, Long.class);
        return n == null ? 0 : n;
    }

    private static String body(String commitSha) {
        return "{\"repository\":\"octocat/hello\",\"branch\":\"main\",\"commitSha\":\"" + commitSha + "\"}";
    }

    @Test
    void oauthToCommitAnalysisWorkflow() throws Exception {
        // 1. Login hook: user row + encrypted credentials, then redirect to the frontend.
        var principal = new DefaultOAuth2User(AuthorityUtils.createAuthorityList("ROLE_USER"),
                Map.of("id", 583231L, "login", "octocat", "name", "The Octocat",
                        "html_url", "https://github.com/octocat", "avatar_url", "https://avatars/octocat"), "id");
        var authentication = new OAuth2AuthenticationToken(principal, principal.getAuthorities(), "github");
        var request = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();
        authorizedClients.saveAuthorizedClient(new OAuth2AuthorizedClient(
                registrations.findByRegistrationId("github"), "583231",
                new OAuth2AccessToken(OAuth2AccessToken.TokenType.BEARER, "gho_stored",
                        Instant.now(), Instant.now().plusSeconds(3600))), authentication, request, response);
        loginSuccessHandler.onAuthenticationSuccess(request, response, authentication);

        assertThat(response.getRedirectedUrl()).isEqualTo("http://localhost:5173");
        long userId = userRepository.findUserId(583231L).orElseThrow();
        assertThat(userRepository.findCredentials(userId).orElseThrow().accessToken()).isEqualTo("gho_stored");
        byte[] raw = jdbc.queryForObject("SELECT access_token_enc FROM github_credentials WHERE user_id = ?",
                byte[].class, userId);
        assertThat(new String(raw, StandardCharsets.ISO_8859_1)).doesNotContain("gho_stored");

        // 2. Account details.
        mvc.perform(get("/api/me").with(octocat()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.login").value("octocat"));

        // 3. Browsing is read-only: nothing lands in the repository tables.
        mvc.perform(get("/api/repos").with(octocat()))
                .andExpect(status().isOk()).andExpect(jsonPath("$[0].full_name").value("octocat/hello"));
        mvc.perform(get("/api/repos/octocat/hello/branches").with(octocat()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.items[0].name").value("main"));
        mvc.perform(get("/api/repos/octocat/hello/branch").param("name", "main").with(octocat()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.isDefault").value(true));
        mvc.perform(get("/api/repos/octocat/hello/commits/" + COMMIT_A).with(octocat()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.additions").value(2));
        assertThat(count("repositories")).isZero();

        // 4. Explicit sync writes repo + access link; languages arrive with the single-repo sync.
        mvc.perform(post("/api/repos/sync").with(octocat()).with(csrf()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.repositoriesSynced").value(1));
        assertThat(count("repositories")).isEqualTo(1);
        assertThat(count("user_repositories")).isEqualTo(1);
        assertThat(count("repository_languages")).isZero();
        mvc.perform(post("/api/repos/octocat/hello/sync").with(octocat()).with(csrf()))
                .andExpect(status().isOk());
        assertThat(count("repository_languages")).isEqualTo(2);

        // 5. State-changing calls need CSRF.
        mvc.perform(post("/api/analyses").with(octocat()).contentType(MediaType.APPLICATION_JSON).content(body(COMMIT_A)))
                .andExpect(status().isForbidden());

        // 6. Analysis request: queued with 8 stages, Location header.
        String created = mvc.perform(post("/api/analyses").with(octocat()).with(csrf())
                        .header("Idempotency-Key", "key-1")
                        .contentType(MediaType.APPLICATION_JSON).content(body(COMMIT_A)))
                .andExpect(status().isAccepted())
                .andExpect(header().exists("Location"))
                .andExpect(jsonPath("$.status").value("QUEUED"))
                .andExpect(jsonPath("$.stages.length()").value(9))
                .andReturn().getResponse().getContentAsString();
        long analysisId = ((Number) JsonPath.read(created, "$.id")).longValue();

        // 7. Idempotency: same key + same request -> same analysis; same key + other commit -> 409.
        String replay = mvc.perform(post("/api/analyses").with(octocat()).with(csrf())
                        .header("Idempotency-Key", "key-1")
                        .contentType(MediaType.APPLICATION_JSON).content(body(COMMIT_A)))
                .andExpect(status().isAccepted())
                .andReturn().getResponse().getContentAsString();
        assertThat(((Number) JsonPath.read(replay, "$.id")).longValue()).isEqualTo(analysisId);
        mvc.perform(post("/api/analyses").with(octocat()).with(csrf())
                        .header("Idempotency-Key", "key-1")
                        .contentType(MediaType.APPLICATION_JSON).content(body(COMMIT_B)))
                .andExpect(status().isConflict());
        assertThat(count("analyses")).isEqualTo(1);

        // 8. A commit that is not in the branch history is rejected before anything is stored.
        mvc.perform(post("/api/analyses").with(octocat()).with(csrf())
                        .contentType(MediaType.APPLICATION_JSON).content(body(COMMIT_OFF)))
                .andExpect(status().isUnprocessableEntity());
        assertThat(count("analyses")).isEqualTo(1);

        // 9. Reading: owner sees it, another user does not.
        mvc.perform(get("/api/analyses/" + analysisId).with(octocat()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.commitSha").value(COMMIT_A));
        mvc.perform(get("/api/analyses/" + analysisId).with(signedIn(999, "mallory")))
                .andExpect(status().isNotFound());
    }

    @Test
    void syncAllRollsBackEveryChangeWhenARepositoryUpsertFails() {
        long userId = jdbc.queryForObject("""
            INSERT INTO users (github_id, github_username)
            VALUES (?, ?)
            RETURNING user_id
            """, Long.class, 987654321L, "rollback-test");

        // Different GitHub IDs, but the same full_name.
        GithubRepo first = githubRepo(
                91001L, "first", "rollback-owner/duplicate"
        );

        GithubRepo second = githubRepo(
                91002L, "second", "rollback-owner/duplicate"
        );

        try {
            assertThatThrownBy(() ->
                    repositorySyncService.syncAll(
                            userId,
                            new CompleteRepositorySnapshot(List.of(first, second))
                    )
            ).isInstanceOf(DataIntegrityViolationException.class);

            // The first repository was inserted before the second failed.
            // Its insert must have been rolled back.
            Long repositoryCount = jdbc.queryForObject("""
                SELECT count(*)
                FROM repositories
                WHERE github_repository_id IN (?, ?)
                """, Long.class, 91001L, 91002L);

            Long linkCount = jdbc.queryForObject("""
                SELECT count(*)
                FROM user_repositories
                WHERE user_id = ?
                """, Long.class, userId);

            assertThat(repositoryCount).isZero();
            assertThat(linkCount).isZero();

        } finally {
            // Keep the integration-test database clean, even if an assertion fails.
            jdbc.update("""
                DELETE FROM repositories
                WHERE github_repository_id IN (?, ?)
                """, 91001L, 91002L);

            jdbc.update("DELETE FROM users WHERE user_id = ?", userId);
        }
    }

    @Test
    void githubOAuthCallbackCompletesLoginAndPersistsCredentials() throws Exception {
        // 1. Start the OAuth authorization flow.
        MvcResult authorizationResult = mvc.perform(
                        get("/oauth2/authorization/github"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        String authorizationUrl =
                authorizationResult.getResponse().getRedirectedUrl();

        assertThat(authorizationUrl).isNotNull();

        var sessionCookie = authorizationResult.getResponse()
                .getCookie("SESSION");

        assertThat(sessionCookie).isNotNull();
        assertThat(sessionCookie.getValue()).isNotBlank();

        String state = UriComponentsBuilder
                .fromUriString(authorizationUrl)
                .build()
                .getQueryParams()
                .getFirst("state");

        state = URLDecoder.decode(state, StandardCharsets.UTF_8);

        assertThat(state).isNotBlank();

        // 2. Simulate GitHub redirecting back with an authorization code.
        mvc.perform(get("/login/oauth2/code/github")
                .cookie(sessionCookie)
                .param("code", "mock-authorization-code")
                .param("state", state));

        // 3. Verify that the GitHub account was persisted.
        Long userId = userRepository.findUserId(777001L).orElseThrow();

        // 4. Verify that credentials were persisted.
        var credentials = userRepository.findCredentials(userId)
                .orElseThrow();

        assertThat(credentials.accessToken())
                .isEqualTo("gho_mock_oauth_token");

        // 5. // Verify that the database stores encrypted bytes, not plaintext.
        byte[] storedToken = jdbc.queryForObject(
                "SELECT access_token_enc FROM github_credentials WHERE user_id = ?",
                byte[].class,
                userId
        );

        assertThat(storedToken)
                .isNotNull()
                .isNotEmpty()
                .isNotEqualTo("gho_mock_oauth_token".getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void githubOAuthCallbackRejectsInvalidState() throws Exception {
        // Start authorization flow.
        MvcResult authorizationResult = mvc.perform(
                        get("/oauth2/authorization/github"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        var sessionCookie = authorizationResult.getResponse()
                .getCookie("SESSION");

        assertThat(sessionCookie).isNotNull();
        assertThat(sessionCookie.getValue()).isNotBlank();

        // Submit callback with an incorrect state.
        mvc.perform(get("/login/oauth2/code/github")
                .cookie(sessionCookie)
                .param("code", "mock-authorization-code")
                .param("state", "invalid-state"));

        // No account or credentials should have been created.
        assertThat(userRepository.findUserId(777001L)).isEmpty();

        Integer credentialsCount = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM github_credentials gc
                JOIN users u ON u.user_id = gc.user_id
                WHERE u.github_id = ?
                """,
                Integer.class,
                777001L
        );

        assertThat(credentialsCount).isZero();
    }

    private static GithubRepo githubRepo(long id, String name, String fullName) {
        return new GithubRepo(
                id,
                name,
                fullName,
                "Rollback test",
                "https://github.com/" + fullName,
                "https://github.com/" + fullName + ".git",
                null,
                false,
                false,
                false,
                "Java",
                List.of(),
                0,
                0,
                0,
                "main",
                "public",
                null,
                null,
                null,
                new GithubRepo.Owner(
                        583231L,
                        "rollback-owner",
                        "https://github.com/rollback-owner",
                        "User"
                )
        );
    }
}
