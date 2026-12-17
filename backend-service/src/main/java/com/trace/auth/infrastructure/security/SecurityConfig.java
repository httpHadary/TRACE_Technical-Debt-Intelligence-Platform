package com.trace.auth.infrastructure.security;

import com.trace.auth.infrastructure.security.oauth.LoginSuccessHandler;
import com.trace.auth.infrastructure.security.SpaCsrfTokenRequestHandler;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.authentication.LoginUrlAuthenticationEntryPoint;
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.security.web.util.matcher.MediaTypeRequestMatcher;
import org.springframework.security.web.util.matcher.NegatedRequestMatcher;

import java.util.List;
import java.util.Set;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            LoginSuccessHandler loginSuccessHandler,
            @Value("${trace.frontend-url}") String frontendUrl,
            @Value("${trace.csrf.cookie-domain:}") String csrfCookieDomain) throws Exception {

        CookieCsrfTokenRepository csrfRepository = CookieCsrfTokenRepository.withHttpOnlyFalse();
        if (!csrfCookieDomain.isBlank()) {
            // Needed when frontend and API live on sibling subdomains (app.example.com / api.example.com).
            csrfRepository.setCookieCustomizer(c -> c.domain(csrfCookieDomain));
        }

        MediaTypeRequestMatcher htmlMatcher =
                new MediaTypeRequestMatcher(MediaType.TEXT_HTML);

        htmlMatcher.setIgnoredMediaTypes(Set.of(MediaType.ALL));

        http.cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/error").permitAll()
                        .anyRequest().authenticated())
                // Browser flow: unauthenticated users are redirected to GitHub's login/consent page,
                // and after a successful login they land on the frontend.
                .oauth2Login(oauth -> oauth.successHandler(loginSuccessHandler))
                // Session-cookie auth + state-changing endpoints (POST /api/analyses) => CSRF protection.
                // The SPA reads the XSRF-TOKEN cookie and echoes it in the X-XSRF-TOKEN header.
                .csrf(csrf -> csrf
                        .csrfTokenRepository(csrfRepository)
                        .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()))
                .exceptionHandling(ex -> ex
                        // API requests always receive 401 (clean JSON-friendly response, no redirect).
                        .defaultAuthenticationEntryPointFor(
                                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED),
                                PathPatternRequestMatcher.pathPattern("/api/**")
                        )

                        // Browser requests receive a redirect to GitHub login.
                        .defaultAuthenticationEntryPointFor(
                                new LoginUrlAuthenticationEntryPoint("/oauth2/authorization/github"),
                                htmlMatcher
                        )

                        // Non-browser requests receive 401.
                        .defaultAuthenticationEntryPointFor(
                                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED),
                                new NegatedRequestMatcher(htmlMatcher)
                        )
                )
                .logout(logout -> logout.logoutSuccessUrl(frontendUrl));
        return http.build();
    }

    /**
     * Only needed when the React app is served from a different origin than this API. Credentials are enabled
     * (session cookie), so origins must be listed explicitly: never "*".
     */
    @Bean
    CorsConfigurationSource corsConfigurationSource(@Value("${trace.cors.allowed-origins}") List<String> origins) {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(origins);
        config.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        config.setAllowedHeaders(List.of("Content-Type", "Accept", "X-XSRF-TOKEN", "Idempotency-Key"));
        config.setExposedHeaders(List.of("Location", "Retry-After"));
        config.setAllowCredentials(true);
        config.setMaxAge(3600L);
        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
