package com.smartdesk.ticket.api;

import com.smartdesk.ticket.domain.TicketComment;

import java.time.Instant;
import java.util.UUID;

public record CommentResponse(
        UUID id,
        UUID ticketId,
        UUID authorId,
        String authorName,
        String content,
        Instant createdAt
) {
    public static CommentResponse from(TicketComment comment) {
        return new CommentResponse(comment.getId(), comment.getTicketId(), comment.getAuthorId(),
                comment.getAuthorName(), comment.getContent(), comment.getCreatedAt());
    }
}
