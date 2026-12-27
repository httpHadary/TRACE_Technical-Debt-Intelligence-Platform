
package com.trace.dbmigration;

import com.trace.analysis.infrastructure.persistence.AnalysisRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@Testcontainers
class DatabaseMigrationIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:17-alpine")
                    .withDatabaseName("trace_test")
                    .withUsername("trace_test")
                    .withPassword("trace_test");

    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        // Required GitHub OAuth properties for application startup.
        registry.add(
                "spring.security.oauth2.client.registration.github.client-id",
                () -> "test-client-id"
        );
        registry.add(
                "spring.security.oauth2.client.registration.github.client-secret",
                () -> "test-client-secret"
        );
    }

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private AnalysisRepository analysisRepository;

    @Test
    void shouldConnectToPostgreSQL() {
        String database = jdbcTemplate.queryForObject(
                "SELECT current_database()",
                String.class
        );

        assertEquals("trace_test", database);
    }

    @Test
    void shouldExecuteBaselineMigrationOnce() {
        Integer successfulMigrations = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM flyway_schema_history
                WHERE version = '1'
                  AND success = TRUE
                """,
                Integer.class
        );

        assertEquals(1, successfulMigrations);
    }

    @Test
    void shouldCreateEssentialDatabaseTables() {
        Integer tableCount = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_type = 'BASE TABLE'
                  AND table_name IN (
                      'users',
                      'repositories',
                      'analyses',
                      'analysis_stages',
                      'analysis_files'
                  )
                """,
                Integer.class
        );

        assertEquals(5, tableCount);
    }

    @Test
    void shouldLoadJdbcTemplateBean() {
        assertNotNull(jdbcTemplate);
    }

    @Test
    void shouldReturnForecastsForTheIndividualFiles() {
        long userId = jdbcTemplate.queryForObject("""
                INSERT INTO users(github_id, github_username)
                VALUES (9001, 'forecast-user') RETURNING user_id
                """, Long.class);
        long repositoryId = jdbcTemplate.queryForObject("""
                INSERT INTO repositories(github_repository_id, owner_github_id, owner_github_username,
                    owner_type, repo_name, full_name, repo_url, clone_url)
                VALUES (9002, 9001, 'forecast-user', 'User', 'repo', 'forecast-user/repo', 'repo', 'repo')
                RETURNING repository_id
                """, Long.class);
        long analysisId = jdbcTemplate.queryForObject("""
                INSERT INTO analyses(repository_id, requested_by, branch, commit_sha, commit_date)
                VALUES (?, ?, 'main', ?, '2026-12-08T12:00:00Z') RETURNING analysis_id
                """, Long.class, repositoryId, userId, "a".repeat(40));
        long fileA = insertFile(analysisId, repositoryId, "A.java");
        long fileB = insertFile(analysisId, repositoryId, "B.java");
        long fileC = insertFile(analysisId, repositoryId, "Dependency.java");

        jdbcTemplate.update("""
                INSERT INTO td_forecasts(analysis_id, analysis_file_id, ai_model_version,
                    horizon_unit, horizon, predicted_td_minutes, predicted_change_minutes, forecast_status)
                VALUES (?, ?, 'persistence-v1', 'revision_step', 3, 10, 0, 'AVAILABLE'),
                       (?, ?, 'persistence-v1', 'revision_step', 3, 90, 0, 'AVAILABLE')
                """, analysisId, fileA, analysisId, fileB);
        jdbcTemplate.update("""
                INSERT INTO td_forecasts(analysis_id, analysis_file_id, ai_model_version,
                    horizon_unit, horizon, forecast_status, unavailable_reason)
                VALUES (?, ?, 'persistence-v1', 'revision_step', 3, 'UNAVAILABLE', 'MISSING_FILE_TD_MEASUREMENT')
                """, analysisId, fileC);
        jdbcTemplate.update("""
                INSERT INTO td_forecasts(analysis_id, analysis_file_id, ai_model_version, predicted_td_minutes)
                VALUES (?, ?, 'legacy-chronos', 100)
                """, analysisId, fileA);

        var files = analysisRepository.findFiles(analysisId, userId, 0, 10, "path").items();
        assertEquals(3, files.size());
        assertEquals(new BigDecimal("10"), files.get(0).forecasts().points().get(0).predictedValue());
        assertEquals(new BigDecimal("90"), files.get(1).forecasts().points().get(0).predictedValue());
        assertEquals("UNAVAILABLE", files.get(2).forecasts().status());
        assertNull(files.get(2).forecasts().points().get(0).predictedValue());
        assertEquals(1, files.get(0).forecasts().points().size());

        var detail = analysisRepository.findFileDetail(analysisId, fileB, userId).orElseThrow();
        assertEquals(files.get(1).forecasts(), detail.file().forecasts());
        var page = analysisRepository.findFiles(analysisId, userId, 1, 1, "path").items();
        assertEquals(files.get(1).forecasts(), page.get(0).forecasts());
        assertTrue(analysisRepository.findFileDetail(analysisId, fileB, userId + 1).isEmpty());
    }

    @Test
    void shouldReturnPinnedWeeklyDebtHistoryAndPreserveUnknownOrigin() {
        long userId = jdbcTemplate.queryForObject("""
                INSERT INTO users(github_id, github_username)
                VALUES (9011, 'history-user') RETURNING user_id
                """, Long.class);
        long repositoryId = jdbcTemplate.queryForObject("""
                INSERT INTO repositories(github_repository_id, owner_github_id, owner_github_username,
                    owner_type, repo_name, full_name, repo_url, clone_url)
                VALUES (9012, 9011, 'history-user', 'User', 'repo', 'history-user/repo', 'repo', 'repo')
                RETURNING repository_id
                """, Long.class);
        String origin = "c".repeat(40);
        long analysisId = jdbcTemplate.queryForObject("""
                INSERT INTO analyses(repository_id, requested_by, branch, commit_sha, commit_date)
                VALUES (?, ?, 'main', ?, '2026-12-08T12:00:00Z') RETURNING analysis_id
                """, Long.class, repositoryId, userId, origin);
        jdbcTemplate.update("""
                INSERT INTO analysis_project_td_history(analysis_id, revision, revision_index,
                    sampled_week, observed_at, domain_id, maintainability, reliability, security)
                VALUES (?, ?, 0, '2026-11-24', '2026-11-24T00:00:00Z', 'test-profile', 10, 20, 0),
                       (?, ?, 1, '2026-12-01', '2026-12-01T00:00:00Z', 'test-profile', 20, 20, 5),
                       (?, ?, 2, '2026-12-08', '2026-12-08T12:00:00Z', 'test-profile', NULL, NULL, NULL)
                """, analysisId, "a".repeat(40), analysisId, "b".repeat(40), analysisId, origin);
        var trend = analysisRepository.findDebtTrend(analysisId, userId).orElseThrow();
        assertEquals(origin, trend.currentSnapshot().revision());
        assertNull(trend.currentSnapshot().value());
        assertEquals("AVAILABLE", trend.historical().status());
        assertEquals(java.util.List.of(new BigDecimal("30"), new BigDecimal("45")),
                trend.historical().points().stream().map(point -> point.value()).toList());
        assertEquals(java.util.List.of(0, 1),
                trend.historical().points().stream().map(point -> point.revisionIndex()).toList());
        assertTrue(analysisRepository.findDebtTrend(analysisId, userId + 1).isEmpty());
    }

    private long insertFile(long analysisId, long repositoryId, String path) {
        return jdbcTemplate.queryForObject("""
                INSERT INTO analysis_files(analysis_id, repository_id, path, file_name)
                VALUES (?, ?, ?, ?) RETURNING file_id
                """, Long.class, analysisId, repositoryId, path, path);
    }
}
