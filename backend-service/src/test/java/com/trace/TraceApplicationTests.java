package com.trace;

import org.springframework.test.context.bean.override.mockito.MockitoBean;
import com.trace.auth.infrastructure.persistence.UserRepository;
import com.trace.analysis.infrastructure.persistence.AnalysisRepository;
import com.trace.catalog.infrastructure.persistence.RepositoryCatalogRepository;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
        "spring.security.oauth2.client.registration.github.client-id=test-id",
        "spring.security.oauth2.client.registration.github.client-secret=test-secret",
        "spring.autoconfigure.exclude=" +
                "org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration," +
                "org.springframework.boot.flyway.autoconfigure.FlywayAutoConfiguration"
})
@MockitoBean(types = {UserRepository.class, AnalysisRepository.class, RepositoryCatalogRepository.class})
class TraceApplicationTests {

    @Test
    void contextLoads() {
    }

}
