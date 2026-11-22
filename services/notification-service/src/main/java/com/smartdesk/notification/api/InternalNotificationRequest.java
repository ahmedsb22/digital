package com.smartdesk.notification.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record InternalNotificationRequest(
        @NotNull String userId,
        @NotBlank String type,
        @NotBlank String title,
        @NotBlank String message,
        String ticketId
) {
}
