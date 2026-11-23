package com.smartdesk.ticket.kafka;

import com.smartdesk.common.audit.AuditEvent;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class AuditEventPublisher {
    private static final Logger log = LoggerFactory.getLogger(AuditEventPublisher.class);
    private final KafkaTemplate<String, AuditEvent> kafkaTemplate;

    public AuditEventPublisher(KafkaTemplate<String, AuditEvent> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(AuditEvent event) {
        log.info("Publication événement d'audit : {}", event.action());
        kafkaTemplate.send("audit-events", event.resourceId().toString(), event);
    }
}
