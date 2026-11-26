package com.smartdesk.gateway.filter;

import com.smartdesk.common.security.JwtService;
import com.smartdesk.common.security.JwtUser;
import com.smartdesk.common.web.SecurityHeaders;
import org.springframework.cloud.gateway.filter.GatewayFilterChain;
import org.springframework.cloud.gateway.filter.GlobalFilter;
import org.springframework.core.Ordered;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import java.nio.charset.StandardCharsets;
import java.util.List;

/**
 * Point d'entrée sécurisé : valide le JWT, nettoie les en-têtes internes fournis par le client
 * puis propage l'identité de l'utilisateur aux microservices.
 */
@Component
public class JwtAuthenticationFilter implements GlobalFilter, Ordered {

    private static final List<String> PUBLIC_PATHS = List.of(
            "/api/auth/login",
            "/api/auth/register",
            "/api/auth/password-reset/",
            "/actuator/health"
    );

    private final JwtService jwtService;

    public JwtAuthenticationFilter(JwtService jwtService) {
        this.jwtService = jwtService;
    }

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
        String path = exchange.getRequest().getURI().getPath();
        // T22 : les routes internes ne sont jamais exposées par la passerelle.
        if (path.startsWith("/api/auth/internal/")) {
            return unauthorized(exchange, "Route interne bloquée");
        }
        if (exchange.getRequest().getMethod() == HttpMethod.OPTIONS || isPublic(path)) {
            return chain.filter(exchange);
        }

        String authorization = exchange.getRequest().getHeaders().getFirst(HttpHeaders.AUTHORIZATION);
        if (authorization == null || !authorization.startsWith("Bearer ")) {
            return unauthorized(exchange, "Jeton d'authentification manquant");
        }

        try {
            JwtUser user = jwtService.parseToken(authorization.substring(7).trim());
            ServerHttpRequest request = exchange.getRequest().mutate()
                    .headers(headers -> {
                        headers.remove(SecurityHeaders.USER_ID);
                        headers.remove(SecurityHeaders.USER_EMAIL);
                        headers.remove(SecurityHeaders.USER_NAME);
                        headers.remove(SecurityHeaders.USER_ROLE);
                        headers.remove(SecurityHeaders.USER_DEPARTMENT);
                        headers.set(SecurityHeaders.USER_ID, user.id().toString());
                        headers.set(SecurityHeaders.USER_EMAIL, nullSafe(user.email()));
                        headers.set(SecurityHeaders.USER_NAME, nullSafe(user.fullName()));
                        headers.set(SecurityHeaders.USER_ROLE, user.role().name());
                        headers.set(SecurityHeaders.USER_DEPARTMENT, nullSafe(user.department()));
                    })
                    .build();
            return chain.filter(exchange.mutate().request(request).build());
        } catch (Exception ex) {
            return unauthorized(exchange, "Jeton d'authentification invalide ou expiré");
        }
    }

    private boolean isPublic(String path) {
        return PUBLIC_PATHS.stream().anyMatch(path::startsWith);
    }

    private String nullSafe(String value) {
        return value == null ? "" : value;
    }

    private Mono<Void> unauthorized(ServerWebExchange exchange, String message) {
        exchange.getResponse().setStatusCode(HttpStatus.UNAUTHORIZED);
        exchange.getResponse().getHeaders().setContentType(MediaType.APPLICATION_JSON);
        String body = "{\"status\":401,\"error\":\"Unauthorized\",\"message\":\"" + message + "\"}";
        return exchange.getResponse().writeWith(Mono.just(
                exchange.getResponse().bufferFactory().wrap(body.getBytes(StandardCharsets.UTF_8))));
    }

    @Override
    public int getOrder() {
        return -100;
    }
}
