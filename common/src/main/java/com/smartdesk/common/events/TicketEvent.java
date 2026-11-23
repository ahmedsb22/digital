package com.smartdesk.common.events;

import java.time.Instant;
import java.util.UUID;

/**
 * Événement métier publié par ticket-service sur le topic Kafka {@code ticket-events}
 * et consommé par notification-service.
 *
 * <p>{@code eventId} sert de clé d'idempotence : Kafka garantit « au moins une fois »,
 * le consommateur doit donc ignorer un événement déjà traité.</p>
 */
public record TicketEvent(
        UUID eventId,
        String type,
        UUID ticketId,
        String reference,
        UUID userId,
        String title,
        String message,
        Instant occurredAt) {

    public static TicketEvent of(String type, UUID ticketId, String reference, UUID userId,
                                 String title, String message) {
        return new TicketEvent(UUID.randomUUID(), type, ticketId, reference, userId,
                title, message, Instant.now());
    }
}
