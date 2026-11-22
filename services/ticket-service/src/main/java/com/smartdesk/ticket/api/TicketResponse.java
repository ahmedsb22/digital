package com.smartdesk.ticket.api;

import com.smartdesk.ticket.domain.Ticket;
import com.smartdesk.ticket.domain.TicketCategory;
import com.smartdesk.ticket.domain.TicketPriority;
import com.smartdesk.ticket.domain.TicketStatus;

import java.time.Instant;
import java.util.UUID;

public record TicketResponse(
        UUID id,
        String reference,
        String title,
        String description,
        TicketCategory category,
        TicketPriority priority,
        TicketStatus status,
        UUID createdById,
        String createdByName,
        String createdByEmail,
        UUID assignedToId,
        String assignedToName,
        String aiSuggestion,
        String resolutionNote,
        long commentsCount,
        Instant createdAt,
        Instant updatedAt,
        Instant resolvedAt
) {
    public static TicketResponse from(Ticket ticket, long commentsCount) {
        return new TicketResponse(
                ticket.getId(),
                ticket.getReference(),
                ticket.getTitle(),
                ticket.getDescription(),
                ticket.getCategory(),
                ticket.getPriority(),
                ticket.getStatus(),
                ticket.getCreatedById(),
                ticket.getCreatedByName(),
                ticket.getCreatedByEmail(),
                ticket.getAssignedToId(),
                ticket.getAssignedToName(),
                ticket.getAiSuggestion(),
                ticket.getResolutionNote(),
                commentsCount,
                ticket.getCreatedAt(),
                ticket.getUpdatedAt(),
                ticket.getResolvedAt()
        );
    }
}
