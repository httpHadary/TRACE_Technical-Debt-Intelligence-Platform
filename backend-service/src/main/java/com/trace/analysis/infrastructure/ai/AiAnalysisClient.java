package com.trace.analysis.infrastructure.ai;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.ResourceAccessException;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

/** Internal HTTP client for starting the AI pipeline over the Docker network. */
@Component
public class AiAnalysisClient {

    private static final Logger log = LoggerFactory.getLogger(AiAnalysisClient.class);

    private final HttpClient client;
    private final URI endpoint;
    private final JsonMapper jsonMapper;

    public AiAnalysisClient(JsonMapper jsonMapper,
                            @Value("${trace.ai-service.url:http://ai-service:8000}") String baseUrl) {
        this.client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(5))
                .build();
        this.endpoint = URI.create(baseUrl.replaceAll("/$", "") + "/internal/analyses");
        this.jsonMapper = jsonMapper;
    }

    public void trigger(long analysisId, long repositoryId, String repository, String branch, String commitSha) {
        String body;
        try {
            body = jsonMapper.writeValueAsString(Map.of(
                    "analysisId", analysisId,
                    "repositoryId", repositoryId,
                    "repository", repository,
                    "branch", branch,
                    "commitSha", commitSha));
        } catch (JacksonException ex) {
            throw new IllegalStateException("Could not serialize the AI analysis trigger.", ex);
        }

        byte[] payload = body.getBytes(StandardCharsets.UTF_8);
        log.info("Submitting AI analysis trigger ({} JSON bytes)", payload.length);

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
                .build();
        log.info("AI request publisher length: {} bytes", request.bodyPublisher().orElseThrow().contentLength());
        try {
            HttpResponse<Void> response = client.send(request, HttpResponse.BodyHandlers.discarding());
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new RestClientException("AI service rejected analysis trigger (status "
                        + response.statusCode() + ").");
            }
        } catch (IOException ex) {
            throw new ResourceAccessException("Could not reach AI service.", ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new RestClientException("Interrupted while contacting AI service.", ex);
        }
    }
}
