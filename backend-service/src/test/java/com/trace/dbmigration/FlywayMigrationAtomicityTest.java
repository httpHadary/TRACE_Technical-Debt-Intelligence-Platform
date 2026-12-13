
package com.trace.dbmigration;

import org.flywaydb.core.Flyway;
import org.flywaydb.core.api.FlywayException;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class FlywayMigrationAtomicityTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:17-alpine")
                    .withDatabaseName("trace_test")
                    .withUsername("trace_test")
                    .withPassword("trace_test");

    @Test
    void failedHistoryInsertionShouldRollbackMigrationAndAllowRetry()
            throws Exception {

        Flyway flyway = Flyway.configure()
                .dataSource(
                        postgres.getJdbcUrl(),
                        postgres.getUsername(),
                        postgres.getPassword()
                )
                .locations("classpath:db/migration")
                .baselineVersion("0")
                .load();

        // Create the Flyway history table with a baseline at version 0.
        // This allows V1 to execute normally.
        flyway.baseline();

        // Force Flyway's V1 history insertion to fail.
        execute("""
                CREATE FUNCTION reject_v1_history_insert()
                RETURNS TRIGGER AS $$
                BEGIN
                    IF NEW.version = '1' THEN
                        RAISE EXCEPTION 'Forced V1 history insertion failure';
                    END IF;

                    RETURN NEW;
                END;
                $$ LANGUAGE plpgsql
                """);

        execute("""
                CREATE TRIGGER reject_v1_history
                BEFORE INSERT ON flyway_schema_history
                FOR EACH ROW
                EXECUTE FUNCTION reject_v1_history_insert()
                """);

        // The migration must fail when Flyway attempts to record V1.
        assertThrows(FlywayException.class, flyway::migrate);

        // The schema changes must have rolled back.
        assertFalse(exists("SELECT to_regclass('public.users') IS NOT NULL"));

        assertFalse(exists("""
                SELECT EXISTS (
                    SELECT 1
                    FROM pg_type
                    WHERE typname = 'enum_analysis_stages'
                )
                """));

        // No V1 history record should have been committed.
        assertEquals(
                0,
                queryInt("""
                        SELECT COUNT(*)
                        FROM flyway_schema_history
                        WHERE version = '1'
                        """)
        );

        // Remove the injected failure.
        execute("DROP TRIGGER reject_v1_history ON flyway_schema_history");
        execute("DROP FUNCTION reject_v1_history_insert()");

        // Retry must succeed.
        flyway.migrate();

        assertTrue(exists(
                "SELECT to_regclass('public.users') IS NOT NULL"
        ));

        assertTrue(exists("""
                SELECT EXISTS (
                    SELECT 1
                    FROM pg_type
                    WHERE typname = 'enum_analysis_stages'
                )
                """));

        assertEquals(
                1,
                queryInt("""
                        SELECT COUNT(*)
                        FROM flyway_schema_history
                        WHERE version = '1'
                          AND success = TRUE
                        """)
        );
    }

    private void execute(String sql) throws Exception {
        try (Connection connection = DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
        );
             Statement statement = connection.createStatement()) {
            statement.execute(sql);
        }
    }

    private boolean exists(String sql) throws Exception {
        try (Connection connection = DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
        );
             Statement statement = connection.createStatement();
             ResultSet resultSet = statement.executeQuery(sql)) {

            resultSet.next();
            return resultSet.getBoolean(1);
        }
    }

    private int queryInt(String sql) throws Exception {
        try (Connection connection = DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
        );
             Statement statement = connection.createStatement();
             ResultSet resultSet = statement.executeQuery(sql)) {

            resultSet.next();
            return resultSet.getInt(1);
        }
    }
}