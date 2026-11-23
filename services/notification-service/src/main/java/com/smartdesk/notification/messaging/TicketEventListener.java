package com.smartdesk.notification.messaging;

import com.smartdesk.common.events.TicketEvent;
import com.smartdesk.notification.domain.Notification;
import com.smartdesk.notification.domain.NotificationRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

/**
 * Remplace l'appel HTTP interne quand {@code app.kafka.enabled=true}.
 * Le {@code eventId} est réutilisé comme identifiant de notification : un événement
 * redélivré est donc ignoré (idempotence « au moins une fois » de Kafka).
 */
@Component
@ConditionalOnProperty(name = "app.kafka.enabled", havingValue = "true")
public class TicketEventListener {

    private static final Logger log = LoggerFactory.getLogger(TicketEventListener.class);

    private final NotificationRepository repository;

    public TicketEventListener(NotificationRepository repository) {
        this.repository = repository;
    }

    @KafkaListener(
            topics = "${app.kafka.topic:ticket-events}",
            groupId = "${app.kafka.group-id:notification-service}")
    public void onTicketEvent(TicketEvent event) {
        if (event == null || event.userId() == null || event.eventId() == null) {
            log.warn("Événement ignoré : identifiant ou destinataire manquant");
            return;
        }
        if (repository.existsById(event.eventId())) {
            log.debug("Événement {} déjà traité", event.eventId());
            return;
        }
        Notification notification = new Notification();
        notification.setId(event.eventId());
        notification.setUserId(event.userId());
        notification.setType(event.type());
        notification.setTitle(event.title());
        notification.setMessage(event.message());
        notification.setTicketId(event.ticketId());
        notification.setRead(false);
        notification.setCreatedAt(event.occurredAt() == null ? java.time.Instant.now() : event.occurredAt());
        repository.save(notification);
        log.info("Notification {} enregistrée depuis Kafka (ticket {})",
                event.type(), event.reference());
    }
}
