package com.smartdesk.ticket;

import com.smartdesk.common.web.SecurityHeaders;
import com.smartdesk.ticket.client.AiClient;
import com.smartdesk.ticket.client.NotificationClient;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

import static org.hamcrest.Matchers.startsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * Test d'intégration avec un vrai PostgreSQL (Testcontainers) et une application
 * complète démarrée sans Docker requis si indisponible. Vérifie le contrat HTTP de
 * POST /api/tickets : énumération invalide -> 400, création valide -> 201.
 *
 * Les clients sortants (IA, notifications) sont remplacés par des mocks pour rester
 * rapides et sans dépendance réseau externe.
 */
@Testcontainers(disabledWithoutDocker = true)
@SpringBootTest
@AutoConfigureMockMvc
class TicketPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("ticket_db")
            .withUsername("support")
            .withPassword("support_pass");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @MockBean
    private AiClient aiClient;

    @MockBean
    private NotificationClient notificationClient;

    @Autowired
    private MockMvc mvc;

    @Test
    void invalidCategoryIsRejectedWithBadRequest() throws Exception {
        String payload = """
                {"title":"Test enum","description":"Catégorie inconnue","category":"NOT_A_CATEGORY","priority":"HIGH"}
                """;

        mvc.perform(post("/api/tickets")
                        .header(SecurityHeaders.USER_ID, UUID.randomUUID().toString())
                        .header(SecurityHeaders.USER_EMAIL, "user@smartdesk.io")
                        .header(SecurityHeaders.USER_NAME, "Utilisateur Test")
                        .header(SecurityHeaders.USER_ROLE, "COLLABORATOR")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(payload))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.status").value(400));
    }

    @Test
    void validTicketIsCreated() throws Exception {
        UUID userId = UUID.randomUUID();
        String payload = """
                {"title":"Imprimante inaccessible","description":"Plus aucun poste n'imprime","category":"NETWORK","priority":"HIGH"}
                """;

        mvc.perform(post("/api/tickets")
                        .header(SecurityHeaders.USER_ID, userId.toString())
                        .header(SecurityHeaders.USER_EMAIL, "agent@smartdesk.io")
                        .header(SecurityHeaders.USER_NAME, "Agent Test")
                        .header(SecurityHeaders.USER_ROLE, "AGENT")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(payload))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.reference").value(startsWith("TCK-")))
                .andExpect(jsonPath("$.status").value("OPEN"))
                .andExpect(jsonPath("$.category").value("NETWORK"))
                .andExpect(jsonPath("$.priority").value("HIGH"))
                .andExpect(jsonPath("$.createdById").value(userId.toString()));
    }
}