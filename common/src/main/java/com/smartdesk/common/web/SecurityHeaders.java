package com.smartdesk.common.web;

/**
 * En-têtes internes injectés par l'API Gateway après validation du JWT.
 * Les clients externes ne doivent jamais pouvoir les fournir : la gateway les supprime.
 */
public final class SecurityHeaders {

    public static final String USER_ID = "X-User-Id";
    public static final String USER_EMAIL = "X-User-Email";
    public static final String USER_NAME = "X-User-Name";
    public static final String USER_ROLE = "X-User-Role";
    public static final String USER_DEPARTMENT = "X-User-Department";
    public static final String INTERNAL_TOKEN = "X-Internal-Token";

    private SecurityHeaders() {
    }
}
