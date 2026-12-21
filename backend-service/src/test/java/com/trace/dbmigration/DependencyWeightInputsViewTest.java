
package com.trace.dbmigration;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

@SpringBootTest
@Testcontainers
class DependencyWeightInputsViewTest {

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

    private Long userId;
    private Long repositoryId;
    private Long analysisId;
    private Long sourceFileId;
    private Long targetFileId;

    @BeforeEach
    void setUp() {
        userId = jdbcTemplate.queryForObject(
                """
                INSERT INTO users (github_id, github_username)
                VALUES (10001, 'test-user')
                RETURNING user_id
                """,
                Long.class
        );

        repositoryId = jdbcTemplate.queryForObject(
                """
                INSERT INTO repositories (
                    github_repository_id,
                    owner_github_id,
                    owner_github_username,
                    owner_type,
                    repo_name,
                    full_name,
                    repo_url,
                    clone_url
                )
                VALUES (
                    20001,
                    20001,
                    'test-owner',
                    'User'::repo_owner_type,
                    'test-repo',
                    'test-owner/test-repo',
                    'https://github.com/test-owner/test-repo',
                    'https://github.com/test-owner/test-repo.git'
                )
                RETURNING repository_id
                """,
                Long.class
        );

        analysisId = jdbcTemplate.queryForObject(
                """
                INSERT INTO analyses (
                    repository_id,
                    requested_by,
                    branch,
                    commit_sha
                )
                VALUES (?, ?, 'main', 'test-commit')
                RETURNING analysis_id
                """,
                Long.class,
                repositoryId,
                userId
        );

        sourceFileId = insertFile("src/Source.java", "Source.java");
        targetFileId = insertFile("src/Target.java", "Target.java");

        jdbcTemplate.update(
                """
                INSERT INTO file_dependencies (
                    analysis_id,
                    from_file_id,
                    to_file_id,
                    dependency_count,
                    dependency_types
                )
                VALUES (?, ?, ?, 3, ARRAY['usage']::TEXT[])
                """,
                analysisId,
                sourceFileId,
                targetFileId
        );
    }

    @AfterEach
    void tearDown() {
        if (repositoryId != null) {
            jdbcTemplate.update(
                    "DELETE FROM repositories WHERE repository_id = ?",
                    repositoryId
            );
        }

        if (userId != null) {
            jdbcTemplate.update(
                    "DELETE FROM users WHERE user_id = ?",
                    userId
            );
        }
    }

    @Test
    void shouldPreserveMissingCommitHistoryAsNull() {
        insertCochangeCount(5);

        DependencyWeightInputs inputs = loadDependencyWeightInputs();

        assertNull(inputs.ni());
        assertNull(inputs.nij());
    }

    @Test
    void shouldCalculateCochangeCountWhenBothHistoryRecordsExist() {
        insertCommitCount(10);
        insertCochangeCount(5);

        DependencyWeightInputs inputs = loadDependencyWeightInputs();

        assertEquals(10, inputs.ni());
        assertEquals(5, inputs.nij());
    }

    @Test
    void shouldTreatMissingCochangeRecordAsZeroWhenCommitHistoryExists() {
        insertCommitCount(10);

        DependencyWeightInputs inputs = loadDependencyWeightInputs();

        assertEquals(10, inputs.ni());
        assertEquals(0, inputs.nij());
    }

    private Long insertFile(String path, String fileName) {
        return jdbcTemplate.queryForObject(
                """
                INSERT INTO analysis_files (
                    analysis_id,
                    repository_id,
                    path,
                    file_name,
                    file_extension,
                    language
                )
                VALUES (?, ?, ?, ?, 'java', 'Java')
                RETURNING file_id
                """,
                Long.class,
                analysisId,
                repositoryId,
                path,
                fileName
        );
    }

    private void insertCommitCount(int commitsInWindow) {
        jdbcTemplate.update(
                """
                INSERT INTO file_commit_counts (
                    analysis_file_id,
                    commits_in_window,
                    window_days
                )
                VALUES (?, ?, 90)
                """,
                sourceFileId,
                commitsInWindow
        );
    }

    private void insertCochangeCount(int cochangeCount) {
        jdbcTemplate.update(
                """
                INSERT INTO file_cochange (
                    analysis_id,
                    file_a_id,
                    file_b_id,
                    cochange_count
                )
                VALUES (?, ?, ?, ?)
                """,
                analysisId,
                Math.min(sourceFileId, targetFileId),
                Math.max(sourceFileId, targetFileId),
                cochangeCount
        );
    }

    private DependencyWeightInputs loadDependencyWeightInputs() {
        return jdbcTemplate.queryForObject(
                """
                SELECT n_i, n_ij
                FROM vw_dependency_weight_inputs
                WHERE analysis_id = ?
                  AND from_file_id = ?
                  AND to_file_id = ?
                """,
                (rs, rowNum) -> new DependencyWeightInputs(
                        rs.getObject("n_i", Integer.class),
                        rs.getObject("n_ij", Integer.class)
                ),
                analysisId,
                sourceFileId,
                targetFileId
        );
    }

    private record DependencyWeightInputs(Integer ni, Integer nij) {
    }
}
