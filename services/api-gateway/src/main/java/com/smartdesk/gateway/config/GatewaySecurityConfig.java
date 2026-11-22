package com.smartdesk.gateway.config;

import com.smartdesk.common.security.JwtService;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GatewaySecurityConfig {

    @Bean
    public JwtService jwtService(
            @Value("${app.jwt.secret}") String secret,
            @Value("${app.jwt.ttl-seconds:86400}") long ttlSeconds,
            @Value("${app.jwt.issuer:smartdesk}") String issuer) {
        return new JwtService(secret, ttlSeconds, issuer);
    }
}
