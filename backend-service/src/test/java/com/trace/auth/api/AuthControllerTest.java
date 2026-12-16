package com.trace.auth.api;

import com.trace.auth.infrastructure.persistence.UserRepository;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import com.trace.analysis.infrastructure.persistence.AnalysisRepository;
import com.trace.catalog.infrastructure.persistence.RepositoryCatalogRepository;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "spring.security.oauth2.client.registration.github.client-id=test-id",
        "spring.security.oauth2.client.registration.github.client-secret=test-secret",
        "spring.autoconfigure.exclude=" +
                "org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration," +
                "org.springframework.boot.flyway.autoconfigure.FlywayAutoConfiguration"
})
@AutoConfigureMockMvc
@MockitoBean(types = {UserRepository.class, AnalysisRepository.class, RepositoryCatalogRepository.class})
class AuthControllerTest {

    @Autowired MockMvc mvc;

    @Test
    void meReturnsProfileFromGithubAttributes() throws Exception {
        mvc.perform(get("/api/me").with(oauth2Login().attributes(a -> {
                    a.put("id", 583231);
                    a.put("login", "octocat");
                    a.put("name", "The Octocat");
                    a.put("avatar_url", "https://avatars.githubusercontent.com/u/583231");
                    a.put("html_url", "https://github.com/octocat");
                })))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(583231))
                .andExpect(jsonPath("$.login").value("octocat"))
                .andExpect(jsonPath("$.name").value("The Octocat"))
                .andExpect(jsonPath("$.avatarUrl").value("https://avatars.githubusercontent.com/u/583231"))
                .andExpect(jsonPath("$.profileUrl").value("https://github.com/octocat"));
    }

    @Test
    void meHandlesGithubUsersWithoutAPublicName() throws Exception {
        mvc.perform(get("/api/me").with(oauth2Login().attributes(a -> {
                    a.put("id", 42);
                    a.put("login", "anon");
                })))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.login").value("anon"))
                .andExpect(jsonPath("$.name").doesNotExist());
    }

    @Test
    void meHandlesIdsLargerThanAnInt() throws Exception {
        mvc.perform(get("/api/me").with(oauth2Login().attributes(a -> {
                    a.put("id", 9_876_543_210L);
                    a.put("login", "newuser");
                })))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(9_876_543_210L));
    }

    @Test
    void meRejectsAnonymousWith401() throws Exception {
        mvc.perform(get("/api/me")).andExpect(status().isUnauthorized());
    }
}