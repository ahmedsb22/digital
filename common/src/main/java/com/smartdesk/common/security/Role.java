package com.smartdesk.common.security;

public enum Role {
    COLLABORATOR,
    AGENT,
    ADMIN;

    public static Role from(String value) {
        if (value == null || value.isBlank()) {
            return COLLABORATOR;
        }
        return Role.valueOf(value.trim().toUpperCase());
    }
}
