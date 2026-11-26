package com.smartdesk.auth.api;

/**
 * Réponse volontairement neutre : elle ne révèle pas si l'adresse existe.
 * `resetToken` n'est renseigné que si `app.reset.expose-token=true` (démonstration
 * locale, jamais en production).
 */
public record PasswordResetResponse(String message, String resetToken) {
}
