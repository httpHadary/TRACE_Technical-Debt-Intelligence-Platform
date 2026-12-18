package com.trace.analysis.infrastructure.ai;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/** Internal HTTP client for starting the AI pipeline over the Docker network. */
@Component
public class AiAnalysisClient {

    private final RestClient client;

    public AiAnalysisClient(RestClient.Builder builder,
                            @Value("${trace.ai-service.url:http://ai-service:8000}") String baseUrl) {
        this.client = builder.baseUrl(baseUrl).build();
    }

    public void trigger(long analysisId, long repositoryId, String repository, String branch, String commitSha) {
        client.post()
                .uri("/internal/analyses")
                .body(new AnalysisTrigger(analysisId, repositoryId, repository, branch, commitSha))
                .retrieve()
                .toBodilessEntity();
    }

    private record AnalysisTrigger(long analysisId, long repositoryId, String repository,
                                  String branch, String commitSha) {}
}
