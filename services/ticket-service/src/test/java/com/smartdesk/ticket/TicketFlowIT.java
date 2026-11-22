package com.smartdesk.ticket;

import com.smartdesk.ticket.api.CommentResponse;
import com.smartdesk.ticket.api.TicketResponse;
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
class TicketFlowIT {

    @Autowired
    private TestRestTemplate rest;

    @BeforeEach
    void enablePatch() {
        rest.getRestTemplate().setRequestFactory(new HttpComponentsClientHttpRequestFactory());
    }

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", () -> "jdbc:postgresql://"
                + env("DB_HOST", "127.0.0.1") + ":" + env("DB_PORT", "5432") + "/ticket_db");
        registry.add("spring.datasource.username", () -> env("DB_USER", "postgres"));
        registry.add("spring.datasource.password", () -> env("DB_PASSWORD", ""));
    }

    @Test
    void collaboratorCreatesTicketAndAgentProcessesIt() {
        UUID collaboratorId = UUID.randomUUID();
        UUID agentId = UUID.randomUUID();
        HttpHeaders collaborator = identity(collaboratorId, "it.collaborator@smartdesk.io", "Collaborateur IT", "COLLABORATOR");
        HttpHeaders agent = identity(agentId, "it.agent@smartdesk.io", "Agent IT", "AGENT");
        HttpHeaders admin = identity(UUID.randomUUID(), "it.admin@smartdesk.io", "Admin IT", "ADMIN");

        Map<String, Object> payload = Map.of(
                "title", "Imprimante inaccessible depuis le VLAN invités",
                "description", "Les postes du VLAN invités ne voient plus l'imprimante réseau depuis ce matin.",
                "category", "NETWORK",
                "priority", "HIGH");

        ResponseEntity<TicketResponse> created = rest.exchange("/api/tickets", HttpMethod.POST,
                new HttpEntity<>(payload, collaborator), TicketResponse.class);
        assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        TicketResponse ticket = created.getBody();
        assertThat(ticket).isNotNull();
        assertThat(ticket.reference()).startsWith("TCK-");
        assertThat(ticket.status().name()).isEqualTo("OPEN");
        assertThat(ticket.createdById()).isEqualTo(collaboratorId);

        ResponseEntity<TicketResponse[]> ownTickets = rest.exchange("/api/tickets", HttpMethod.GET,
                new HttpEntity<>(collaborator), TicketResponse[].class);
        assertThat(ownTickets.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(ownTickets.getBody()).anyMatch(item -> item.id().equals(ticket.id()));

        ResponseEntity<CommentResponse> comment = rest.exchange("/api/tickets/" + ticket.id() + "/comments",
                HttpMethod.POST, new HttpEntity<>(Map.of("content", "Merci de vérifier le routeur du VLAN."), agent),
                CommentResponse.class);
        assertThat(comment.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(comment.getBody().authorName()).isEqualTo("Agent IT");

        Map<String, Object> update = Map.of(
                "status", "IN_PROGRESS",
                "assignedToId", agentId.toString(),
                "assignedToName", "Agent IT",
                "priority", "URGENT");
        ResponseEntity<TicketResponse> updated = rest.exchange("/api/tickets/" + ticket.id(), HttpMethod.PATCH,
                new HttpEntity<>(update, agent), TicketResponse.class);
        assertThat(updated.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(updated.getBody().status().name()).isEqualTo("IN_PROGRESS");
        assertThat(updated.getBody().priority().name()).isEqualTo("URGENT");
        assertThat(updated.getBody().assignedToName()).isEqualTo("Agent IT");

        ResponseEntity<CommentResponse[]> comments = rest.exchange("/api/tickets/" + ticket.id() + "/comments",
                HttpMethod.GET, new HttpEntity<>(collaborator), CommentResponse[].class);
        assertThat(comments.getBody()).hasSize(1);

        ResponseEntity<Map> stats = rest.exchange("/api/tickets/stats", HttpMethod.GET,
                new HttpEntity<>(agent), Map.class);
        assertThat(stats.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(stats.getBody()).containsKeys("totalTickets", "byStatus", "byPriority");

        ResponseEntity<String> collaboratorStats = rest.exchange("/api/tickets/stats", HttpMethod.GET,
                new HttpEntity<>(collaborator), String.class);
        assertThat(collaboratorStats.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);

        ResponseEntity<Void> forbiddenDelete = rest.exchange("/api/tickets/" + ticket.id(), HttpMethod.DELETE,
                new HttpEntity<>(agent), Void.class);
        assertThat(forbiddenDelete.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);

        ResponseEntity<Void> deleted = rest.exchange("/api/tickets/" + ticket.id(), HttpMethod.DELETE,
                new HttpEntity<>(admin), Void.class);
        assertThat(deleted.getStatusCode()).isEqualTo(HttpStatus.NO_CONTENT);
    }

    private static HttpHeaders identity(UUID id, String email, String name, String role) {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-User-Id", id.toString());
        headers.set("X-User-Email", email);
        headers.set("X-User-Name", name);
        headers.set("X-User-Role", role);
        return headers;
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }
}
