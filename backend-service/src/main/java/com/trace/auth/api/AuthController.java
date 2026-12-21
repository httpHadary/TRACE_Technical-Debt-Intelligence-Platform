package com.trace.auth.api;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/api")
public class AuthController {

    /** Account details of the signed-in GitHub user (taken from GitHub's GET /user, fetched at login). */
    @GetMapping("/me")
    public MeResponse me(@AuthenticationPrincipal OAuth2User user) {
        Map<String, Object> a = user.getAttributes();
        return new MeResponse(
                toLong(a.get("id")),
                asString(a.get("login")),
                asString(a.get("name")),
                asString(a.get("avatar_url")),
                asString(a.get("html_url")),
                asString(a.get("type")),
                asString(a.get("email")),
                asString(a.get("bio")),
                asString(a.get("company")),
                asString(a.get("location")),
                asString(a.get("blog")),
                toInt(a.get("public_repos")),
                toInt(a.get("followers")),
                toInt(a.get("following")),
                asString(a.get("created_at")));
    }

    public record MeResponse(Long id, String login, String name, String avatarUrl, String profileUrl,
                             String type, String email, String bio, String company, String location,
                             String blog, Integer publicRepos, Integer followers, Integer following,
                             String createdAt) {}

    private static Long toLong(Object value) {
        return value instanceof Number n ? n.longValue() : null;
    }

    private static Integer toInt(Object value) {
        return value instanceof Number n ? n.intValue() : null;
    }

    private static String asString(Object value) {
        return value == null ? null : value.toString();
    }
}
