package com.smartdesk.notification.api;

import com.smartdesk.common.web.SecurityHeaders;
import com.smartdesk.notification.domain.Notification;
import com.smartdesk.notification.domain.NotificationRepository;
import com.smartdesk.notification.error.ApiException;
import jakarta.validation.Valid;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/notifications")
public class NotificationController {

    private final NotificationRepository repository;
    private final String internalToken;

    public NotificationController(NotificationRepository repository,
                                  @Value("${app.internal-token:internal-dev-token}") String internalToken) {
        this.repository = repository;
        this.internalToken = internalToken;
    }

    @PostMapping("/internal")
    @ResponseStatus(HttpStatus.CREATED)
    public NotificationResponse createInternal(
            @RequestHeader(value = SecurityHeaders.INTERNAL_TOKEN, required = false) String token,
            @Valid @RequestBody InternalNotificationRequest request) {
        if (token == null || !token.equals(internalToken)) {
            throw ApiException.forbidden("Jeton interne invalide");
        }
        Notification notification = new Notification();
        notification.setId(UUID.randomUUID());
        notification.setUserId(UUID.fromString(request.userId()));
        notification.setType(request.type());
        notification.setTitle(request.title());
        notification.setMessage(request.message());
        if (request.ticketId() != null && !request.ticketId().isBlank()) {
            notification.setTicketId(UUID.fromString(request.ticketId()));
        }
        notification.setRead(false);
        notification.setCreatedAt(Instant.now());
        repository.save(notification);
        return NotificationResponse.from(notification);
    }

    @GetMapping
    public List<NotificationResponse> list(@RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                           @RequestParam(defaultValue = "50") int limit) {
        return repository.findByUserIdOrderByCreatedAtDesc(userId).stream()
                .limit(Math.max(1, Math.min(limit, 200)))
                .map(NotificationResponse::from)
                .toList();
    }

    @GetMapping("/unread-count")
    public Map<String, Long> unreadCount(@RequestHeader(SecurityHeaders.USER_ID) UUID userId) {
        return Map.of("count", repository.countByUserIdAndReadFalse(userId));
    }

    @PatchMapping("/{id}/read")
    @Transactional
    public NotificationResponse markRead(@RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                         @PathVariable UUID id) {
        Notification notification = repository.findById(id)
                .orElseThrow(() -> ApiException.notFound("Notification introuvable"));
        if (!notification.getUserId().equals(userId)) {
            throw ApiException.forbidden("Accès non autorisé à cette notification");
        }
        notification.setRead(true);
        return NotificationResponse.from(notification);
    }

    @PatchMapping("/read-all")
    @Transactional
    public Map<String, Integer> markAllRead(@RequestHeader(SecurityHeaders.USER_ID) UUID userId) {
        List<Notification> unread = repository.findByUserIdAndReadFalseOrderByCreatedAtDesc(userId);
        unread.forEach(n -> n.setRead(true));
        return Map.of("updated", unread.size());
    }

    @DeleteMapping("/{id}")
    @Transactional
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                       @PathVariable UUID id) {
        Notification notification = repository.findById(id)
                .orElseThrow(() -> ApiException.notFound("Notification introuvable"));
        if (!notification.getUserId().equals(userId)) {
            throw ApiException.forbidden("Accès non autorisé à cette notification");
        }
        repository.delete(notification);
    }

    @DeleteMapping
    @Transactional
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void deleteAll(@RequestHeader(SecurityHeaders.USER_ID) UUID userId) {
        repository.deleteByUserId(userId);
    }
}
