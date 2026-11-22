package com.smartdesk.auth;

import com.smartdesk.auth.api.AuthResponse;
import com.smartdesk.auth.api.UserResponse;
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
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@EnabledIfEnvironmentVariable(named = "SMARTDESK_DB_IT", matches = "true")
class AuthFlowIT {

    @Autowired
    private TestRestTemplate rest;

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", () -> "jdbc:postgresql://"
                + env("DB_HOST", "127.0.0.1") + ":" + env("DB_PORT", "5432") + "/auth_db");
        registry.add("spring.datasource.username", () -> env("DB_USER", "postgres"));
        registry.add("spring.datasource.password", () -> env("DB_PASSWORD", ""));
    }

    @Test
    void registerLoginAndAccessProfile() {
        String email = "it." + UUID.randomUUID().toString().substring(0, 8) + "@smartdesk.io";
        Map<String, Object> registration = Map.of(
                "email", email,
                "password", "Password@123",
                "fullName", "Test Intégration",
                "department", "QA");

        ResponseEntity<AuthResponse> registered = rest.postForEntity("/api/auth/register", registration, AuthResponse.class);
        assertThat(registered.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(registered.getBody()).isNotNull();
        UserResponse user = registered.getBody().user();
        assertThat(user.email()).isEqualTo(email);
        assertThat(user.role().name()).isEqualTo("COLLABORATOR");
        assertThat(registered.getBody().token()).isNotBlank();

        ResponseEntity<AuthResponse> login = rest.postForEntity("/api/auth/login",
                Map.of("email", email, "password", "Password@123"), AuthResponse.class);
        assertThat(login.getStatusCode()).isEqualTo(HttpStatus.OK);
        String token = login.getBody().token();
        assertThat(token).isNotBlank();

        ResponseEntity<UserResponse> me = rest.exchange("/api/auth/me", HttpMethod.GET,
                new HttpEntity<>(identity(user, "COLLABORATOR", token)), UserResponse.class);
        assertThat(me.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(me.getBody().id()).isEqualTo(user.id());
    }

    @Test
    void collaboratorCannotListUsersButAdminCan() {
        UUID collaboratorId = UUID.randomUUID();
        UserResponse fake = new UserResponse(collaboratorId, "nobody@smartdesk.io", "Nobody", null, null, true, null);

        ResponseEntity<String> forbidden = rest.exchange("/api/auth/users", HttpMethod.GET,
                new HttpEntity<>(identity(fake, "COLLABORATOR", null)), String.class);
        assertThat(forbidden.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);

        ResponseEntity<UserResponse[]> users = rest.exchange("/api/auth/users", HttpMethod.GET,
                new HttpEntity<>(identity(fake, "ADMIN", null)), UserResponse[].class);
        assertThat(users.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(users.getBody()).isNotEmpty();

        ResponseEntity<Map> stats = rest.exchange("/api/auth/stats", HttpMethod.GET,
                new HttpEntity<>(identity(fake, "ADMIN", null)), Map.class);
        assertThat(stats.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(stats.getBody()).containsKeys("totalUsers", "admins", "agents", "collaborators");
    }

    private static HttpHeaders identity(UserResponse user, String role, String token) {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-User-Id", user.id().toString());
        headers.set("X-User-Email", user.email());
        headers.set("X-User-Name", user.fullName());
        headers.set("X-User-Role", role);
        if (token != null) {
            headers.setBearerAuth(token);
        }
        return headers;
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }
}
