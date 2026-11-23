package com.smartdesk.common.audit;
import java.time.Instant;
import java.util.UUID;

public record AuditEvent(
    Instant timestamp,
    UUID userId,
    String action,
    String resourceType,
    UUID resourceId,
    String details
) {
    public static AuditEvent of(UUID userId, String action, String resourceType, UUID resourceId, String details) {
        return new AuditEvent(Instant.now(), userId, action, resourceType, resourceId, details);
    }
}
