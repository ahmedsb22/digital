package com.smartdesk.notification;

import com.smartdesk.common.events.TicketEvent;
import com.smartdesk.notification.domain.Notification;
import com.smartdesk.notification.domain.NotificationRepository;
import com.smartdesk.notification.messaging.TicketEventListener;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.annotation.EnableKafka;
import org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory;
import org.springframework.kafka.core.ConsumerFactory;
import org.springframework.kafka.core.DefaultKafkaConsumerFactory;
import org.springframework.kafka.core.DefaultKafkaProducerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.serializer.JsonDeserializer;
import org.springframework.kafka.support.serializer.JsonSerializer;
import org.springframework.kafka.test.EmbeddedKafkaBroker;
import org.springframework.kafka.test.utils.KafkaTestUtils;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/**
 * Vérifie de bout en bout (producteur réel → broker embarqué → @KafkaListener de
 * production) que la notification est créée avec l'identifiant d'événement comme clé
 * d'idempotence. Le repository est mocké : aucun PostgreSQL n'est requis.
 */
class TicketEventKafkaIT {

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

    private final NotificationRepository repository = mock(NotificationRepository.class);

    @Test
    void ticketEventBecomesNotification() throws Exception {
        when(repository.existsById(argThat(id -> id != null))).thenReturn(false);
        try (AnnotationConfigApplicationContext ctx = context()) {
            KafkaTemplate<Object, Object> kafka = ctx.getBean(KafkaTemplate.class);
            UUID ticketId = UUID.randomUUID();
            UUID userId = UUID.randomUUID();
            TicketEvent event = new TicketEvent(UUID.randomUUID(), "TICKET_CREATED", ticketId,
                    "TCK-KAFKA", userId, "Ticket TCK-KAFKA créé",
                    "Votre demande a bien été enregistrée.", Instant.now());

            kafka.send("ticket-events", userId.toString(), event).get(30, TimeUnit.SECONDS);

            verify(repository, timeout(30_000)).save(argThat((Notification n) ->
                    n != null
                            && event.eventId().equals(n.getId())
                            && userId.equals(n.getUserId())
                            && "TICKET_CREATED".equals(n.getType())
                            && "Ticket TCK-KAFKA créé".equals(n.getTitle())
                            && ticketId.equals(n.getTicketId())
                            && !n.isRead()));
        }
    }

    @Test
    void duplicateEventIsIgnored() throws Exception {
        UUID eventId = UUID.randomUUID();
        UUID userId = UUID.randomUUID();
        when(repository.existsById(eventId)).thenReturn(true);
        try (AnnotationConfigApplicationContext ctx = context()) {
            KafkaTemplate<Object, Object> kafka = ctx.getBean(KafkaTemplate.class);
            TicketEvent event = new TicketEvent(eventId, "TICKET_STATUS", UUID.randomUUID(),
                    "TCK-DUP", userId, "Doublon", "Déjà traité", Instant.now());

            kafka.send("ticket-events", userId.toString(), event).get(30, TimeUnit.SECONDS);

            verify(repository, timeout(5_000).times(0)).save(argThat((Notification n) ->
                    n != null && eventId.equals(n.getId())));
        }
    }

    private AnnotationConfigApplicationContext context() {
        Map<String, Object> consumerProps = new HashMap<>(KafkaTestUtils.consumerProps(
                "notification-it-" + UUID.randomUUID(), "false", broker));
        consumerProps.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        ConsumerFactory<String, TicketEvent> consumers = new DefaultKafkaConsumerFactory<>(
                consumerProps, new StringDeserializer(),
                new JsonDeserializer<>(TicketEvent.class, false));

        ConcurrentKafkaListenerContainerFactory<String, TicketEvent> listenerFactory =
                new ConcurrentKafkaListenerContainerFactory<>();
        listenerFactory.setConsumerFactory(consumers);

        Map<String, Object> producerProps = KafkaTestUtils.producerProps(broker);
        producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG, StringSerializer.class);
        producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG, JsonSerializer.class);
        KafkaTemplate<Object, Object> template =
                new KafkaTemplate<>(new DefaultKafkaProducerFactory<>(producerProps));

        AnnotationConfigApplicationContext ctx = new AnnotationConfigApplicationContext();
        // TicketEventListener est @ConditionalOnProperty(app.kafka.enabled=true) :
        // la propriété doit être posée AVANT registerBean (la condition est évaluée
        // à l'enregistrement), sinon le bean n'est pas créé et rien n'est consommé.
        ctx.getEnvironment().getPropertySources().addFirst(new org.springframework.core.env.MapPropertySource(
                "kafka-it", Map.of("app.kafka.enabled", "true")));
        ctx.registerBean(NotificationRepository.class, () -> repository);
        ctx.registerBean(ConsumerFactory.class, () -> consumers);
        ctx.registerBean("kafkaListenerContainerFactory",
                ConcurrentKafkaListenerContainerFactory.class, () -> listenerFactory);
        ctx.registerBean(KafkaTemplate.class, () -> template);
        ctx.registerBean(TicketEventListener.class);
        ctx.register(EnableKafkaConfig.class);
        ctx.refresh();
        return ctx;
    }

    @Configuration
    @EnableKafka
    static class EnableKafkaConfig {
    }
}
