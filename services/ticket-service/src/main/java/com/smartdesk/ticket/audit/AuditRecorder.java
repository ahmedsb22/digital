package com.smartdesk.ticket.audit;

import com.smartdesk.common.audit.AuditEvent;
import com.smartdesk.ticket.kafka.AuditEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.context.ApplicationEventPublisher;
import java.util.UUID;

/**
 * Écrit dans audit_log dans la transaction métier courante (pas de double écriture
 * base/Kafka), puis publie sur audit-events uniquement si la transaction a été validée.
 */
@Service
public class AuditRecorder {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public AuditRecorder(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    public void record(UUID userId, String action, String resourceType,
                       UUID resourceId, String details) {
        jdbc.update(
            "INSERT INTO audit_log (user_id, action, resource_type, resource_id, details) "
          + "VALUES (?, ?, ?, ?, ?::jsonb)",
            userId, action, resourceType, resourceId,
            details == null ? "{}" : details);
        events.publishEvent(new AuditCommitted(userId, action, resourceType, resourceId));
    }

    public record AuditCommitted(UUID userId, String action, String resourceType, UUID resourceId) {}

    @Service
    public static class Listener {
        private final AuditEventPublisher publisher;
        public Listener(AuditEventPublisher publisher) { this.publisher = publisher; }

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void onCommit(AuditCommitted event) {
            try {
                publisher.publish(AuditEvent.of(
                    event.userId(), event.action(), event.resourceType(), event.resourceId(), "{}"));
            } catch (Exception ignored) {
                // Kafka indisponible ne doit jamais annuler une action déjà validée.
            }
        }
    }
}
