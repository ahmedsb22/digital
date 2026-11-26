package com.smartdesk.ticket.api;

import com.smartdesk.ticket.domain.TicketAttachment;

import java.time.Instant;
import java.util.UUID;

public record AttachmentResponse(
        UUID id,
        String filename,
        String contentType,
        long size,
        Instant uploadedAt,
        String downloadUrl) {

    public static AttachmentResponse from(TicketAttachment attachment) {
        return new AttachmentResponse(
                attachment.getId(),
                attachment.getOriginalName(),
                attachment.getContentType(),
                attachment.getSizeBytes(),
                attachment.getCreatedAt(),
                "/api/tickets/" + attachment.getTicketId()
                        + "/attachments/" + attachment.getId());
    }
}
