package com.trace.auth.infrastructure.security.oauth;

import com.trace.auth.application.UserService;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;
import org.springframework.security.web.authentication.SimpleUrlAuthenticationSuccessHandler;
import org.springframework.stereotype.Component;

import java.io.IOException;

/**
 * After GitHub login succeeds: upsert the user, store their encrypted token, then send the browser
 * back to the frontend.
 */
@Component
public class LoginSuccessHandler implements AuthenticationSuccessHandler {

    private final UserService users;
    private final OAuth2AuthorizedClientRepository authorizedClients;
    private final SimpleUrlAuthenticationSuccessHandler redirect;

    public LoginSuccessHandler(UserService users,
                               OAuth2AuthorizedClientRepository authorizedClients,
                               @Value("${trace.frontend-url}") String frontendUrl) {
        this.users = users;
        this.authorizedClients = authorizedClients;
        this.redirect = new SimpleUrlAuthenticationSuccessHandler(frontendUrl);
        this.redirect.setAlwaysUseDefaultTargetUrl(true);
    }

    @Override
    public void onAuthenticationSuccess(HttpServletRequest request, HttpServletResponse response,
                                        Authentication authentication) throws IOException, ServletException {
        if (authentication instanceof OAuth2AuthenticationToken token
                && token.getPrincipal() instanceof OAuth2User principal) {
            long userId = users.registerLogin(principal);
            OAuth2AuthorizedClient client = authorizedClients.loadAuthorizedClient(
                    token.getAuthorizedClientRegistrationId(), authentication, request);
            if (client != null) {
                users.saveCredentials(userId, client);
            }
        }
        redirect.onAuthenticationSuccess(request, response, authentication);
    }
}
