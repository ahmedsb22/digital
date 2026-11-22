package com.smartdesk.ticket.client;

import com.smartdesk.common.web.SecurityHeaders;
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.retry.annotation.Retry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.util.Map;
import java.util.UUID;

@Component
public class NotificationClient {

    private static final Logger log = LoggerFactory.getLogger(NotificationClient.class);

    private final RestClient client;
    private final String internalToken;

    public NotificationClient(RestClient.Builder builder,
                              @Value("${app.notification.url:http://localhost:8084}") String notificationUrl,
                              @Value("${app.internal-token:internal-dev-token}") String internalToken) {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(1500);
        factory.setReadTimeout(3000);
        this.client = builder.baseUrl(notificationUrl).requestFactory(factory).build();
        this.internalToken = internalToken;
    }

    @Retry(name = "notificationService")
    @CircuitBreaker(name = "notificationService", fallbackMethod = "notifyFallback")
    public void notifyUser(UUID userId, String type, String title, String message, UUID ticketId) {
        if (userId == null) {
            return;
        }
        client.post()
                .uri("/api/notifications/internal")
                .header(SecurityHeaders.INTERNAL_TOKEN, internalToken)
                .body(Map.of(
                        "userId", userId.toString(),
                        "type", type,
                        "title", title,
                        "message", message,
                        "ticketId", ticketId == null ? "" : ticketId.toString()))
                .retrieve()
                .toBodilessEntity();
    }

    /** Une notification manquée ne doit pas annuler la création ou la mise à jour du ticket. */
    private void notifyFallback(UUID userId, String type, String title, String message,
                                UUID ticketId, Exception ex) {
        log.warn("Notification non envoyée ({}): {}", type, ex.getMessage());
    }
}
