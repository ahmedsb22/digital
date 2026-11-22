package com.smartdesk.ticket.service;

import com.smartdesk.common.security.Role;

import java.util.UUID;

public record Actor(UUID id, String email, String name, Role role) {

    public boolean isStaff() {
        return role == Role.AGENT || role == Role.ADMIN;
    }
}
