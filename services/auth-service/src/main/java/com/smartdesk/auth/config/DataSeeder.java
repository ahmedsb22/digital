package com.smartdesk.auth.config;

import com.smartdesk.auth.domain.User;
import com.smartdesk.auth.domain.UserRepository;
import com.smartdesk.common.security.Role;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.CommandLineRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

import java.time.Instant;
import java.util.UUID;

/**
 * Crée un jeu de comptes de démonstration (idempotent) pour permettre une démo immédiate.
 */
@Component
public class DataSeeder implements CommandLineRunner {

    private static final Logger log = LoggerFactory.getLogger(DataSeeder.class);

    private final UserRepository users;
    private final PasswordEncoder encoder;
    private final boolean enabled;

    public DataSeeder(UserRepository users, PasswordEncoder encoder,
                      @Value("${app.seed.enabled:true}") boolean enabled) {
        this.users = users;
        this.encoder = encoder;
        this.enabled = enabled;
    }

    @Override
    public void run(String... args) {
        if (!enabled) {
            return;
        }
        seed("admin@smartdesk.io", "Admin@12345", "Amine Cherif", Role.ADMIN, "Direction SI");
        seed("agent@smartdesk.io", "Agent@12345", "Leila Haddad", Role.AGENT, "Support N2");
        seed("sara.benali@smartdesk.io", "User@12345", "Sara Benali", Role.COLLABORATOR, "Finance");
        log.info("Comptes de démonstration disponibles : admin@smartdesk.io / agent@smartdesk.io / sara.benali@smartdesk.io");
    }

    private void seed(String email, String password, String fullName, Role role, String department) {
        if (users.existsByEmailIgnoreCase(email)) {
            return;
        }
        User user = new User();
        user.setId(UUID.randomUUID());
        user.setEmail(email);
        user.setPasswordHash(encoder.encode(password));
        user.setFullName(fullName);
        user.setRole(role);
        user.setDepartment(department);
        user.setActive(true);
        user.setCreatedAt(Instant.now());
        users.save(user);
        log.info("Compte créé : {} ({})", email, role);
    }
}
