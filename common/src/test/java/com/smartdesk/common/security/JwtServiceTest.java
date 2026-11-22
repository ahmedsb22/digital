package com.smartdesk.common.security;

import io.jsonwebtoken.JwtException;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class JwtServiceTest {

    private static final String SECRET = "unit-test-secret-key-with-at-least-32-bytes!!";

    @Test
    void generatesAndParsesToken() {
        JwtService service = new JwtService(SECRET, 3600, "smartdesk");
        JwtUser user = new JwtUser(UUID.randomUUID(), "test@smartdesk.io", "Test User",
                Role.AGENT, "Support");

        JwtUser parsed = service.parseToken(service.generateToken(user));

        assertEquals(user.id(), parsed.id());
        assertEquals(user.email(), parsed.email());
        assertEquals(user.fullName(), parsed.fullName());
        assertEquals(Role.AGENT, parsed.role());
        assertEquals("Support", parsed.department());
    }

    @Test
    void rejectsTokenSignedWithAnotherKey() {
        JwtService issuer = new JwtService(SECRET, 3600, "smartdesk");
        JwtService verifier = new JwtService("another-secret-key-with-at-least-32-bytes!!!", 3600, "smartdesk");
        String token = issuer.generateToken(new JwtUser(UUID.randomUUID(), "a@b.c", "A", Role.ADMIN, null));

        assertThrows(JwtException.class, () -> verifier.parseToken(token));
    }

    @Test
    void rejectsExpiredToken() throws InterruptedException {
        JwtService service = new JwtService(SECRET, 1, "smartdesk");
        String token = service.generateToken(new JwtUser(UUID.randomUUID(), "a@b.c", "A", Role.ADMIN, null));
        Thread.sleep(1500);
        assertThrows(JwtException.class, () -> service.parseToken(token));
    }

    @Test
    void rejectsShortSecret() {
        assertThrows(IllegalArgumentException.class, () -> new JwtService("short", 3600, "smartdesk"));
    }
}
