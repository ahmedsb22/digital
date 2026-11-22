package com.smartdesk.ticket.api;

import com.smartdesk.ticket.domain.TicketPriority;
import com.smartdesk.ticket.domain.TicketStatus;

import java.util.UUID;

public record UpdateTicketRequest(
        TicketStatus status,
        TicketPriority priority,
        UUID assignedToId,
        String assignedToName,
        String resolutionNote
) {
}
