package com.smartdesk.ticket.client;

import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.retry.annotation.Retry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.util.Map;
import java.util.Optional;

@Component
public class AiClient {

    private static final Logger log = LoggerFactory.getLogger(AiClient.class);

    private final RestClient client;

    public AiClient(RestClient.Builder builder, @Value("${app.ai.url:http://localhost:8000}") String aiUrl) {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(2000);
        factory.setReadTimeout(20000);
        this.client = builder.baseUrl(aiUrl).requestFactory(factory).build();
    }

    /**
     * Demande à l'assistant une suggestion de résolution à partir de la base de connaissances.
     * Les échecs sont comptés par le circuit breaker : au-delà du seuil, les appels suivants
     * sont court-circuités pendant 15 s (fallback immédiat) au lieu d'attendre le timeout.
     */
    @Retry(name = "aiService")
    @CircuitBreaker(name = "aiService", fallbackMethod = "suggestFallback")
    @SuppressWarnings("unchecked")
    public Optional<String> suggestResolution(String title, String description) {
        Map<String, Object> response = client.post()
                .uri("/api/ai/tickets/suggest")
                .body(Map.of("title", title, "description", description))
                .retrieve()
                .body(Map.class);
        if (response == null) {
            return Optional.empty();
        }
        Object suggestion = response.get("suggestion");
        if (suggestion instanceof String text && !text.isBlank()) {
            return Optional.of(text.length() > 4000 ? text.substring(0, 4000) : text);
        }
        return Optional.empty();
    }

    /** L'IA est facultative : la création du ticket ne doit jamais échouer pour autant. */
    private Optional<String> suggestFallback(String title, String description, Exception ex) {
        log.warn("Service IA indisponible pour la suggestion de ticket : {}", ex.getMessage());
        return Optional.empty();
    }
}
