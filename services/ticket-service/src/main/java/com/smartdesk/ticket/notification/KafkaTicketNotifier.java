package com.smartdesk.ticket.notification;

import com.smartdesk.common.events.TicketEvent;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

import java.util.UUID;

/**
 * Transport événementiel : la notification devient un {@link TicketEvent} publié sur
 * Kafka. La publication est asynchrone et une panne du broker est journalisée sans
 * faire échouer la création ou la mise à jour du ticket.
 */
@Component
@ConditionalOnProperty(name = "app.kafka.enabled", havingValue = "true")
public class KafkaTicketNotifier implements TicketNotifier {

    private static final Logger log = LoggerFactory.getLogger(KafkaTicketNotifier.class);

    private final KafkaTemplate<Object, Object> kafka;
    private final String topic;

    public KafkaTicketNotifier(KafkaTemplate<Object, Object> kafka,
                               @Value("${app.kafka.topic:ticket-events}") String topic) {
        this.kafka = kafka;
        this.topic = topic;
    }

    @Override
    public void notify(UUID userId, String type, String title, String message,
                       UUID ticketId, String reference) {
        if (userId == null) {
            return;
        }
        TicketEvent event = TicketEvent.of(type, ticketId, reference, userId, title, message);
        kafka.send(topic, userId.toString(), event).whenComplete((result, ex) -> {
            if (ex != null) {
                log.warn("Événement {} non publié sur {} : {}", type, topic, ex.getMessage());
            } else if (log.isDebugEnabled()) {
                log.debug("Événement {} publié (offset {})", type,
                        result.getRecordMetadata().offset());
            }
        });
    }
}
