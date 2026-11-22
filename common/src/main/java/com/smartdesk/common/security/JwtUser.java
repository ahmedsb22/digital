package com.smartdesk.common.security;

import java.util.UUID;

/**
 * Représente l'utilisateur authentifié extrait d'un jeton JWT.
 */
public record JwtUser(
        UUID id,
        String email,
        String fullName,
        Role role,
        String department
) {
}
