package com.trace.analysis.api;

import com.trace.analysis.api.dto.AnalysisRequest;
import com.trace.analysis.application.AnalysisService;
import com.trace.analysis.api.dto.AnalysisView;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.*;

import java.net.URI;

@RestController
@RequestMapping("/api/analyses")
public class AnalysisController {

    private final AnalysisService service;

    public AnalysisController(AnalysisService service) {
        this.service = service;
    }

    /** Queue an analysis of one commit on one branch. Send an Idempotency-Key header to make retries safe. */
    @PostMapping
    public ResponseEntity<AnalysisView> create(@AuthenticationPrincipal OAuth2User user,
                                               @RegisteredOAuth2AuthorizedClient("github") OAuth2AuthorizedClient client,
                                               @RequestHeader(value = "Idempotency-Key", required = false) String idempotencyKey,
                                               @RequestBody AnalysisRequest body) {
        AnalysisView view = service.request(user, client, body, idempotencyKey);
        return ResponseEntity.accepted().location(URI.create("/api/analyses/" + view.id())).body(view);
    }

    @GetMapping("/{id}")
    public AnalysisView get(@AuthenticationPrincipal OAuth2User user, @PathVariable long id) {
        return service.get(user, id);
    }
}
