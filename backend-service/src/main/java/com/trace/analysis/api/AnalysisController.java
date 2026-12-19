package com.trace.analysis.api;

import com.trace.analysis.api.dto.*;
import com.trace.analysis.application.AnalysisService;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.bind.annotation.RequestParam;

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

    @GetMapping("/{id}/result")
    public AnalysisResultView getResult(@AuthenticationPrincipal OAuth2User user,
                                        @PathVariable long id) {
        return service.getResult(user, id);
    }

    @GetMapping("/{id}/files")
    public AnalysisFilesView getFiles(
            @AuthenticationPrincipal OAuth2User user,
            @PathVariable long id,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(defaultValue = "priority") String sort
    ) {
        return service.getFiles(user, id, page, size, sort);
    }

    @GetMapping("/{id}/files/{fileId}")
    public AnalysisFileDetailView getFileDetail(
            @AuthenticationPrincipal OAuth2User user,
            @PathVariable long id,
            @PathVariable long fileId
    ) {
        return service.getFileDetail(user, id, fileId);
    }

    @GetMapping
    public AnalysisListView getAll(
            @AuthenticationPrincipal OAuth2User user,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size
    ) {
        return service.getAll(user, page, size);
    }


    @GetMapping("/{id}/dependencies")
    public AnalysisDependenciesView getDependencies(
            @AuthenticationPrincipal OAuth2User user,
            @PathVariable long id
    ) {
        return service.getDependencies(user, id);
    }

    @GetMapping("/{id}/comments")
    public AnalysisCommentsView getComments(
            @AuthenticationPrincipal OAuth2User user,
            @PathVariable long id,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) Long fileId,
            @RequestParam(required = false) String type
    ) {
        return service.getComments(user, id, page, size, fileId, type);
    }

    @GetMapping("/{id}/debt-trend")
    public AnalysisDebtTrendView getDebtTrend(
            @AuthenticationPrincipal OAuth2User user,
            @PathVariable long id
    ) {
        return service.getDebtTrend(user, id);
    }
}
