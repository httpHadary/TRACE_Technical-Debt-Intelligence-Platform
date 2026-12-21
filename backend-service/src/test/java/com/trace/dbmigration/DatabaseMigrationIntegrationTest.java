
package com.trace.dbmigration;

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
import static org.junit.jupiter.api.Assertions.assertNotNull;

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
}