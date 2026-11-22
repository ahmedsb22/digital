package com.smartdesk.kb.service;

import com.smartdesk.common.security.Role;

import java.util.UUID;

public record Actor(UUID id, String name, Role role) {
}
