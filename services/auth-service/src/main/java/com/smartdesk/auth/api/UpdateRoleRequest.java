package com.smartdesk.auth.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import com.smartdesk.common.security.Role;

public record UpdateRoleRequest(@NotNull Role role) {
}
