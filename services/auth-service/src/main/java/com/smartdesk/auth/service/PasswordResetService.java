package com.smartdesk.auth.service;

import com.smartdesk.auth.api.PasswordResetResponse;
import com.smartdesk.auth.domain.User;
import com.smartdesk.auth.domain.UserRepository;
import com.smartdesk.auth.entity.PasswordResetToken;
import com.smartdesk.auth.error.ApiException;
import com.smartdesk.auth.repository.PasswordResetTokenRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import java.util.UUID;

@Service
public class PasswordResetService {

    private static final Logger log = LoggerFactory.getLogger(PasswordResetService.class);
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Duration TTL = Duration.ofMinutes(30);

    private final UserRepository users;
    private final PasswordResetTokenRepository tokens;
    private final PasswordEncoder passwordEncoder;
    private final PasswordResetNotifier notifier;

    @Value("${app.reset.expose-token:false}")
    private boolean exposeToken;

    public PasswordResetService(UserRepository users,
                                PasswordResetTokenRepository tokens,
                                PasswordEncoder passwordEncoder,
                                PasswordResetNotifier notifier) {
        this.users = users;
        this.tokens = tokens;
        this.passwordEncoder = passwordEncoder;
        this.notifier = notifier;
    }

    @Transactional
    public PasswordResetResponse request(String rawEmail) {
        String email = rawEmail == null ? "" : rawEmail.trim();
        Optional<User> user = users.findByEmailIgnoreCase(email);
        if (user.isEmpty()) {
            // Réponse identique : pas d'énumération de comptes.
            return new PasswordResetResponse("Si un compte existe, un lien a été envoyé.", null);
        }

        UUID userId = user.get().getId();
        tokens.deleteByUserId(userId);

        byte[] random = new byte[32];
        RANDOM.nextBytes(random);
        String rawToken = Base64.getUrlEncoder().withoutPadding().encodeToString(random);

        PasswordResetToken entity = new PasswordResetToken();
        entity.setId(UUID.randomUUID());
        entity.setUserId(userId);
        entity.setTokenHash(sha256(rawToken));
        entity.setExpiresAt(Instant.now().plus(TTL));
        entity.setUsed(false);
        entity.setCreatedAt(Instant.now());
        tokens.save(entity);

        boolean sent = notifier.send(email, rawToken);
        if (!sent) {
            log.warn("Jeton de réinitialisation généré pour {} mais non envoyé (SMTP absent)", email);
        }
        if (exposeToken) {
            log.warn("Mode démonstration : jeton de reset pour {} = {}", email, rawToken);
        }
        return new PasswordResetResponse(
                "Si un compte existe, un lien a été envoyé.",
                exposeToken ? rawToken : null);
    }

    @Transactional
    public void confirm(String rawToken, String newPassword) {
        String token = rawToken == null ? "" : rawToken.trim();
        PasswordResetToken entity = tokens.findByTokenHash(sha256(token))
                .orElseThrow(() -> ApiException.badRequest("Jeton invalide ou expiré"));
        if (entity.isUsed() || entity.getExpiresAt().isBefore(Instant.now())) {
            throw ApiException.badRequest("Jeton invalide ou expiré");
        }
        User user = users.findById(entity.getUserId())
                .orElseThrow(() -> ApiException.badRequest("Jeton invalide ou expiré"));

        user.setPasswordHash(passwordEncoder.encode(newPassword));
        entity.setUsed(true);
        entity.setUsedAt(Instant.now());
        // Invalide tous les autres jetons de cet utilisateur.
        tokens.deleteByUserId(user.getId());
    }

    private static String sha256(String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest(value.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException exc) {
            throw new IllegalStateException("SHA-256 indisponible", exc);
        }
    }
}
