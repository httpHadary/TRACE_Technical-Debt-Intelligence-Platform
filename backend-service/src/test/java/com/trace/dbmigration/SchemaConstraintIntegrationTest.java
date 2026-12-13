
package com.trace.dbmigration;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class SchemaConstraintIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:17-alpine")
                    .withDatabaseName("trace_test")
                    .withUsername("trace_test")
                    .withPassword("trace_test");

    @Test
    void shouldAcceptCanonicalSatdCategoriesAndValidDependencyTypes()
            throws Exception {

        migrateSchema();

        long userId = insertAndReturnId("""
                INSERT INTO users (github_id, github_username)
                VALUES (1001, 'test-user')
                RETURNING user_id
                """);

        long repositoryId = insertAndReturnId("""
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
                    2001, 3001, 'test-owner', 'User',
                    'test-repo', 'test-owner/test-repo',
                    'https://github.com/test-owner/test-repo',
                    'https://github.com/test-owner/test-repo.git'
                )
                RETURNING repository_id
                """);

        long analysisId = insertAndReturnId("""
                INSERT INTO analyses (
                    repository_id,
                    requested_by,
                    branch,
                    commit_sha
                )
                VALUES (?, ?, 'main', 'abc123')
                RETURNING analysis_id
                """, repositoryId, userId);

        long fromFileId = insertFile(analysisId, repositoryId, "src/A.java");
        long toFileId = insertFile(analysisId, repositoryId, "src/B.java");

        // SATD: all five canonical producer categories must be accepted.
        String[] satdCategories = {
                "DESIGN",
                "REQUIREMENT",
                "DEFECT",
                "TEST",
                "DOCUMENTATION"
        };

        for (String category : satdCategories) {
            assertDoesNotThrow(
                    () -> insertSatdComment(analysisId, fromFileId, category),
                    "Expected SATD category to be accepted: " + category
            );
        }

        // A null category is valid for records without a SATD category.
        assertDoesNotThrow(
                () -> insertSatdComment(analysisId, fromFileId, null)
        );

        // Legacy abbreviation and arbitrary values must be rejected.
        assertThrows(SQLException.class,
                () -> insertSatdComment(analysisId, fromFileId, "doc"));

        assertThrows(SQLException.class,
                () -> insertSatdComment(analysisId, fromFileId, "UNKNOWN"));

        // Dependency types: unknown must be accepted.
        assertDependencyAccepted(
                analysisId, fromFileId, toFileId,
                new String[]{"unknown"}
        );

        // All known types together must be accepted.
        assertDependencyAccepted(
                analysisId, fromFileId, toFileId,
                new String[]{"usage", "inheritance", "implementation"}
        );

        // Empty dependency type arrays must be accepted.
        assertDependencyAccepted(
                analysisId, fromFileId, toFileId,
                new String[]{}
        );

        // Arbitrary dependency types must be rejected.
        assertThrows(SQLException.class,
                () -> insertDependency(
                        analysisId, fromFileId, toFileId,
                        new String[]{"random"}
                ));
    }

    private void migrateSchema() {
        Flyway.configure()
                .dataSource(
                        postgres.getJdbcUrl(),
                        postgres.getUsername(),
                        postgres.getPassword()
                )
                .locations("classpath:db/migration")
                .load()
                .migrate();
    }

    private long insertAndReturnId(String sql, long... parameters)
            throws Exception {

        try (Connection connection = getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            for (int i = 0; i < parameters.length; i++) {
                statement.setLong(i + 1, parameters[i]);
            }

            try (ResultSet resultSet = statement.executeQuery()) {
                assertTrue(resultSet.next());
                return resultSet.getLong(1);
            }
        }
    }

    private long insertFile(
            long analysisId,
            long repositoryId,
            String path
    ) throws Exception {

        try (Connection connection = getConnection();
             PreparedStatement statement = connection.prepareStatement("""
                     INSERT INTO analysis_files (
                         analysis_id,
                         repository_id,
                         path,
                         file_name
                     )
                     VALUES (?, ?, ?, ?)
                     RETURNING file_id
                     """)) {

            statement.setLong(1, analysisId);
            statement.setLong(2, repositoryId);
            statement.setString(3, path);
            statement.setString(
                    4,
                    path.substring(path.lastIndexOf('/') + 1)
            );

            try (ResultSet resultSet = statement.executeQuery()) {
                assertTrue(resultSet.next());
                return resultSet.getLong(1);
            }
        }
    }

    private void insertSatdComment(
            long analysisId,
            long fileId,
            String category
    ) throws Exception {

        try (Connection connection = getConnection();
             PreparedStatement statement = connection.prepareStatement("""
                     INSERT INTO satd_comments (
                         analysis_id,
                         analysis_file_id,
                         comment_text,
                         satd_type
                     )
                     VALUES (?, ?, 'TODO: test comment', ?)
                     """)) {

            statement.setLong(1, analysisId);
            statement.setLong(2, fileId);
            statement.setString(3, category);
            statement.executeUpdate();
        }
    }

    private void assertDependencyAccepted(
            long analysisId,
            long fromFileId,
            long toFileId,
            String[] types
    ) throws Exception {

        insertDependency(analysisId, fromFileId, toFileId, types);

        // Remove the edge so the next case can reuse the same file pair.
        try (Connection connection = getConnection();
             PreparedStatement statement = connection.prepareStatement("""
                     DELETE FROM file_dependencies
                     WHERE analysis_id = ?
                       AND from_file_id = ?
                       AND to_file_id = ?
                     """)) {

            statement.setLong(1, analysisId);
            statement.setLong(2, fromFileId);
            statement.setLong(3, toFileId);
            assertEquals(1, statement.executeUpdate());
        }
    }

    private void insertDependency(
            long analysisId,
            long fromFileId,
            long toFileId,
            String[] types
    ) throws Exception {

        try (Connection connection = getConnection();
             PreparedStatement statement = connection.prepareStatement("""
                     INSERT INTO file_dependencies (
                         analysis_id,
                         from_file_id,
                         to_file_id,
                         dependency_types
                     )
                     VALUES (?, ?, ?, ?)
                     """)) {

            statement.setLong(1, analysisId);
            statement.setLong(2, fromFileId);
            statement.setLong(3, toFileId);
            statement.setArray(
                    4,
                    connection.createArrayOf("text", types)
            );

            statement.executeUpdate();
        }
    }

    private Connection getConnection() throws SQLException {
        return DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
        );
    }
}
