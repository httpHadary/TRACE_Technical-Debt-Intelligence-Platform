package com.trace.auth;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/api")
public class AuthController {

    @GetMapping("/me")
    public MeResponse me(@AuthenticationPrincipal OAuth2User user) {
        Map<String, Object> attrs = user.getAttributes();
        return new MeResponse(
                toLong(attrs.get("id")),
                asString(attrs.get("login")),
                asString(attrs.get("name")),
                asString(attrs.get("avatar_url")),
                asString(attrs.get("html_url")));
    }

    public record MeResponse(Long id, String login, String name, String avatarUrl, String profileUrl) {}

    private static Long toLong(Object value) {
        return value instanceof Number n ? n.longValue() : null;
    }

    private static String asString(Object value) {
        return value == null ? null : value.toString();
    }
}