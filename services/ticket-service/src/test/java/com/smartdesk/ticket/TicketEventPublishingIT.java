package com.smartdesk.ticket;

import com.smartdesk.common.events.TicketEvent;
import com.smartdesk.ticket.notification.KafkaTicketNotifier;
import com.smartdesk.ticket.notification.TicketNotifier;
import org.apache.kafka.clients.consumer.Consumer;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.kafka.core.DefaultKafkaConsumerFactory;
import org.springframework.kafka.core.DefaultKafkaProducerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.serializer.JsonDeserializer;
import org.springframework.kafka.support.serializer.JsonSerializer;
import org.springframework.kafka.test.EmbeddedKafkaBroker;
import org.springframework.kafka.test.utils.KafkaTestUtils;

import java.time.Duration;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Vérifie sans Docker qu'un événement de ticket part réellement sur Kafka avec le
 * contrat JSON attendu par notification-service (broker embarqué, sérialiseurs réels).
 */
class TicketEventPublishingIT {

    private static EmbeddedKafkaBroker broker;

    @BeforeAll
    static void startBroker() {
        broker = new org.springframework.kafka.test.EmbeddedKafkaKraftBroker(1, 1, "ticket-events");
        broker.afterPropertiesSet();
    }

    @AfterAll
    static void stopBroker() {
        if (broker != null) {
            broker.destroy();
        }
    }

    @Test
    void ticketNotificationIsPublishedWithSharedContract() {
        Map<String, Object> producerProps = KafkaTestUtils.producerProps(broker);
        producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG, StringSerializer.class);
        producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG, JsonSerializer.class);
        KafkaTemplate<Object, Object> template =
                new KafkaTemplate<>(new DefaultKafkaProducerFactory<>(producerProps));

        try {
            TicketNotifier notifier = new KafkaTicketNotifier(template, "ticket-events");
            UUID userId = UUID.randomUUID();
            UUID ticketId = UUID.randomUUID();

            notifier.notify(userId, "TICKET_CREATED", "Ticket TCK-KAFKA créé",
                    "Votre demande a bien été enregistrée.", ticketId, "TCK-KAFKA");

            Map<String, Object> consumerProps = KafkaTestUtils.consumerProps(
                    "ticket-it-" + UUID.randomUUID(), "false", broker);
            try (Consumer<String, TicketEvent> consumer = new DefaultKafkaConsumerFactory<>(
                    consumerProps, new StringDeserializer(),
                    new JsonDeserializer<>(TicketEvent.class, false)).createConsumer()) {
                broker.consumeFromAnEmbeddedTopic(consumer, "ticket-events");
                ConsumerRecord<String, TicketEvent> record =
                        KafkaTestUtils.getSingleRecord(consumer, "ticket-events", Duration.ofSeconds(30));

                assertThat(record.key()).isEqualTo(userId.toString());
                TicketEvent event = record.value();
                assertThat(event.eventId()).isNotNull();
                assertThat(event.type()).isEqualTo("TICKET_CREATED");
                assertThat(event.reference()).isEqualTo("TCK-KAFKA");
                assertThat(event.ticketId()).isEqualTo(ticketId);
                assertThat(event.userId()).isEqualTo(userId);
                assertThat(event.occurredAt()).isNotNull();
            }
        } finally {
            template.destroy();
        }
    }
}
