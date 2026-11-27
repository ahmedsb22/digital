package com.smartdesk.auth;

import com.smartdesk.common.security.JwtService;
import com.smartdesk.common.security.JwtUser;
import com.smartdesk.common.security.Role;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/**
 * Test unitaire rapide (sans conteneur) du service JWT partagé : aller-retour
 * émission / validation d'un jeton et rejet d'un secret trop court.
 */
class JwtServiceTest {

    private static final String SECRET = "unit-test-secret-key-at-least-32-bytes-long!!";

    private JwtService newService() {
        return new JwtService(SECRET, 3600, "smartdesk");
    }

    @Test
    void generatesAndParsesTokenRoundTrip() {
        JwtService service = newService();
        UUID id = UUID.randomUUID();
        JwtUser user = new JwtUser(id, "user@smartdesk.io", "Jean Dupont", Role.AGENT, "IT");

        String token = service.generateToken(user);

        assertThat(token).isNotBlank();
        assertThat(service.getTtlSeconds()).isEqualTo(3600);

        JwtUser parsed = service.parseToken(token);
        assertThat(parsed.id()).isEqualTo(id);
        assertThat(parsed.email()).isEqualTo("user@smartdesk.io");
        assertThat(parsed.fullName()).isEqualTo("Jean Dupont");
        assertThat(parsed.role()).isEqualTo(Role.AGENT);
        assertThat(parsed.department()).isEqualTo("IT");
    }

    @Test
    void rejectsSecretTooShort() {
        assertThatThrownBy(() -> new JwtService("too-short", 3600, "smartdesk"))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsTamperedToken() {
        JwtService service = newService();
        JwtUser user = new JwtUser(UUID.randomUUID(), "user@smartdesk.io", "Jean Dupont", Role.ADMIN, "IT");
        String token = service.generateToken(user);

        assertThatThrownBy(() -> service.parseToken(token + "tampered"))
                .isInstanceOf(io.jsonwebtoken.JwtException.class);
    }
}