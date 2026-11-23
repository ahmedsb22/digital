package com.smartdesk.ticket.notification;

import java.util.UUID;

/**
 * Port de notification : le service métier ne sait pas si la notification part en
 * HTTP synchrone (mode historique) ou sur Kafka (mode événementiel).
 */
public interface TicketNotifier {

    void notify(UUID userId, String type, String title, String message, UUID ticketId, String reference);
}
