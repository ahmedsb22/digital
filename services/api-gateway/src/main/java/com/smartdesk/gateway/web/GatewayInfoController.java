package com.smartdesk.gateway.web;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.net.URI;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Point d'entrée HTTP de la passerelle.
 *
 * <p>Sans ce contrôleur, ouvrir {@code http://localhost:8085/} renvoyait une page
 * d'erreur Spring (« Whitelabel Error Page », 404) : aucune route du gateway ne
 * correspondait à {@code /}. On redirige désormais vers l'interface web et on
 * expose un petit point de santé JSON.</p>
 */
@RestController
public class GatewayInfoController {

    private final String frontendUrl;

    public GatewayInfoController(
            @Value("${app.frontend-url:http://localhost:3000}") String frontendUrl) {
        this.frontendUrl = frontendUrl;
    }

    /** Redirige la racine vers le frontend (Vite en local, Nginx en Docker). */
    @GetMapping("/")
    public ResponseEntity<Void> root() {
        return ResponseEntity.status(HttpStatus.FOUND)
                .location(URI.create(frontendUrl))
                .build();
    }

    /** Alias de santé simple, pratique pour les sondes et les scripts. */
    @GetMapping("/health")
    public Map<String, Object> health() {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", "UP");
        body.put("service", "api-gateway");
        body.put("frontend", frontendUrl);
        body.put("timestamp", Instant.now().toString());
        return body;
    }

    /** Informations lisibles sur les points d'entrée disponibles. */
    @GetMapping("/api")
    public Map<String, Object> info() {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("service", "api-gateway");
        body.put("frontend", frontendUrl);
        body.put("health", "/actuator/health");
        body.put("routes", Map.of(
                "auth", "/api/auth/**",
                "tickets", "/api/tickets/**",
                "knowledge-base", "/api/kb/**",
                "notifications", "/api/notifications/**",
                "ai", "/api/ai/**"));
        return body;
    }
}
