package com.smartdesk.ticket;

import com.smartdesk.ticket.error.ApiExceptionHandler;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.mock.web.MockHttpServletRequest;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Test unitaire ciblé du gestionnaire d'exceptions : un corps JSON illisible
 * (énumération inconnue, champ manquant, type incorrect) doit produire un 400
 * explicite et non un 500 générique.
 */
class ApiExceptionHandlerTest {

    private final ApiExceptionHandler handler = new ApiExceptionHandler();

    @Test
    void unreadableBodyProducesBadRequest() {
        MockHttpServletRequest request = new MockHttpServletRequest("POST", "/api/tickets");
        HttpMessageNotReadableException exception = new HttpMessageNotReadableException(
                "JSON parse error: not one of the values accepted for class "
                        + "com.smartdesk.ticket.domain.TicketCategory");

        ResponseEntity<Map<String, Object>> response = handler.handleUnreadable(exception, request);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().get("status")).isEqualTo(400);
        assertThat(response.getBody().get("error")).isEqualTo("Bad Request");
        assertThat(response.getBody().get("path")).isEqualTo("/api/tickets");
        assertThat(response.getBody().get("message")).isInstanceOf(String.class);
        assertThat((String) response.getBody().get("message")).isNotBlank();
    }

    @Test
    void genericExceptionProducesInternalServerError() {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/tickets/00000000-0000-0000-0000-000000000000");
        Exception exception = new RuntimeException("boom");

        ResponseEntity<Map<String, Object>> response = handler.handleUnexpected(exception, request);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().get("status")).isEqualTo(500);
    }
}