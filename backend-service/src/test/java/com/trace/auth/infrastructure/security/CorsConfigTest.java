package com.trace.auth.infrastructure.security;

import com.trace.analysis.infrastructure.persistence.AnalysisRepository;
import com.trace.auth.infrastructure.persistence.UserRepository;
import com.trace.catalog.infrastructure.persistence.RepositoryCatalogRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "spring.autoconfigure.exclude="
                + "org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration,"
                + "org.springframework.boot.flyway.autoconfigure.FlywayAutoConfiguration",
        "spring.security.oauth2.client.registration.github.client-id=id",
        "spring.security.oauth2.client.registration.github.client-secret=secret",
        "trace.frontend-url=http://localhost:5173"
})
@AutoConfigureMockMvc
@MockitoBean(types = {UserRepository.class, AnalysisRepository.class, RepositoryCatalogRepository.class})
class CorsConfigTest {

    @Autowired
    MockMvc mvc;

    @Test
    void preflightFromTheFrontendOriginIsAllowedWithCredentials() throws Exception {
        mvc.perform(options("/api/analyses")
                        .header("Origin", "http://localhost:5173")
                        .header("Access-Control-Request-Method", "POST")
                        .header("Access-Control-Request-Headers", "content-type,x-xsrf-token,idempotency-key"))
                .andExpect(status().isOk())
                .andExpect(header().string("Access-Control-Allow-Origin", "http://localhost:5173"))
                .andExpect(header().string("Access-Control-Allow-Credentials", "true"));
    }

    @Test
    void preflightFromAnotherOriginIsRejected() throws Exception {
        mvc.perform(options("/api/analyses")
                        .header("Origin", "https://evil.example")
                        .header("Access-Control-Request-Method", "POST"))
                .andExpect(status().isForbidden());
    }
}
