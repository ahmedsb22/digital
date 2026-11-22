package com.smartdesk.ticket.api;

import com.smartdesk.ticket.domain.TicketCategory;
import com.smartdesk.ticket.domain.TicketPriority;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateTicketRequest(
        @NotBlank @Size(max = 200) String title,
        @NotBlank @Size(max = 8000) String description,
        @NotNull TicketCategory category,
        TicketPriority priority
) {
}
