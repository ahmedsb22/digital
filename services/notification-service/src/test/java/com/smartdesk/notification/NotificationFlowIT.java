package com.smartdesk.notification;

import com.smartdesk.notification.api.NotificationResponse;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@EnabledIfEnvironmentVariable(named = "SMARTDESK_DB_IT", matches = "true")
class NotificationFlowIT {

    @Autowired
    private TestRestTemplate rest;

    @BeforeEach
    void enablePatch() {
        rest.getRestTemplate().setRequestFactory(new HttpComponentsClientHttpRequestFactory());
    }

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", () -> "jdbc:postgresql://"
                + env("DB_HOST", "127.0.0.1") + ":" + env("DB_PORT", "5432") + "/notification_db");
        registry.add("spring.datasource.username", () -> env("DB_USER", "postgres"));
        registry.add("spring.datasource.password", () -> env("DB_PASSWORD", ""));
    }

    @Test
    void internalNotificationIsDeliveredAndMarkedRead() {
        UUID userId = UUID.randomUUID();
        HttpHeaders internal = new HttpHeaders();
        internal.set("X-Internal-Token", "internal-dev-token");

        ResponseEntity<NotificationResponse> created = rest.exchange("/api/notifications/internal",
                HttpMethod.POST, new HttpEntity<>(Map.of(
                        "userId", userId.toString(),
                        "type", "TICKET_CREATED",
                        "title", "Ticket TCK-TEST créé",
                        "message", "Votre demande a bien été enregistrée."), internal),
                NotificationResponse.class);
        assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(created.getBody().read()).isFalse();

        HttpHeaders userHeaders = new HttpHeaders();
        userHeaders.set("X-User-Id", userId.toString());

        ResponseEntity<NotificationResponse[]> list = rest.exchange("/api/notifications", HttpMethod.GET,
                new HttpEntity<>(userHeaders), NotificationResponse[].class);
        assertThat(list.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(list.getBody()).hasSize(1);
        assertThat(list.getBody()[0].title()).isEqualTo("Ticket TCK-TEST créé");

        ResponseEntity<Map> unread = rest.exchange("/api/notifications/unread-count", HttpMethod.GET,
                new HttpEntity<>(userHeaders), Map.class);
        assertThat(((Number) unread.getBody().get("count")).intValue()).isEqualTo(1);

        ResponseEntity<NotificationResponse> read = rest.exchange(
                "/api/notifications/" + created.getBody().id() + "/read", HttpMethod.PATCH,
                new HttpEntity<>(userHeaders), NotificationResponse.class);
        assertThat(read.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(read.getBody().read()).isTrue();

        ResponseEntity<Map> after = rest.exchange("/api/notifications/unread-count", HttpMethod.GET,
                new HttpEntity<>(userHeaders), Map.class);
        assertThat(((Number) after.getBody().get("count")).intValue()).isZero();
    }

    @Test
    void internalEndpointRejectsInvalidToken() {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Internal-Token", "wrong-token");
        ResponseEntity<String> response = rest.exchange("/api/notifications/internal", HttpMethod.POST,
                new HttpEntity<>(Map.of(
                        "userId", UUID.randomUUID().toString(),
                        "type", "TEST",
                        "title", "Test",
                        "message", "Test"), headers), String.class);
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }
}
