package com.smartdesk.ticket.notification;

import com.smartdesk.ticket.client.NotificationClient;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

import java.util.UUID;

/**
 * Transport par défaut : appel HTTP interne protégé par Resilience4j.
 * Activé quand {@code app.kafka.enabled} vaut false ou n'est pas défini.
 */
@Component
@ConditionalOnProperty(name = "app.kafka.enabled", havingValue = "false", matchIfMissing = true)
public class HttpTicketNotifier implements TicketNotifier {

    private final NotificationClient client;

    public HttpTicketNotifier(NotificationClient client) {
        this.client = client;
    }

    @Override
    public void notify(UUID userId, String type, String title, String message,
                       UUID ticketId, String reference) {
        client.notifyUser(userId, type, title, message, ticketId);
    }
}
