package com.smartdesk.ticket.service;

import com.smartdesk.ticket.api.CommentResponse;
import com.smartdesk.ticket.api.CreateTicketRequest;
import com.smartdesk.ticket.api.TicketResponse;
import com.smartdesk.ticket.api.UpdateCommentRequest;
import com.smartdesk.ticket.api.UpdateTicketRequest;
import com.smartdesk.ticket.client.AiClient;
import com.smartdesk.ticket.notification.TicketNotifier;
import com.smartdesk.ticket.domain.Ticket;
import com.smartdesk.ticket.domain.TicketComment;
import com.smartdesk.ticket.domain.TicketCommentRepository;
import com.smartdesk.ticket.domain.TicketPriority;
import com.smartdesk.ticket.domain.TicketRepository;
import com.smartdesk.ticket.domain.TicketStatus;
import com.smartdesk.ticket.error.ApiException;
import jakarta.persistence.criteria.Predicate;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Service
public class TicketService {

    @org.springframework.beans.factory.annotation.Autowired
    private com.smartdesk.ticket.audit.AuditRecorder audit;


    private final TicketRepository tickets;
    private final TicketCommentRepository comments;
    private final AiClient aiClient;
    private final TicketNotifier notifier;

    public TicketService(TicketRepository tickets, TicketCommentRepository comments,
                         AiClient aiClient, TicketNotifier notifier) {
        this.tickets = tickets;
        this.comments = comments;
        this.aiClient = aiClient;
        this.notifier = notifier;
    }

    @Transactional
    public TicketResponse create(CreateTicketRequest request, Actor actor) {
        Ticket ticket = new Ticket();
        UUID id = UUID.randomUUID();
        ticket.setId(id);
        ticket.setReference("TCK-" + id.toString().replace("-", "").substring(0, 6).toUpperCase());
        ticket.setTitle(request.title().trim());
        ticket.setDescription(request.description().trim());
        ticket.setCategory(request.category());
        ticket.setPriority(request.priority() == null ? TicketPriority.MEDIUM : request.priority());
        ticket.setStatus(TicketStatus.OPEN);
        ticket.setCreatedById(actor.id());
        ticket.setCreatedByName(actor.name());
        ticket.setCreatedByEmail(actor.email());
        ticket.setCreatedAt(Instant.now());
        ticket.setUpdatedAt(Instant.now());

        aiClient.suggestResolution(ticket.getTitle(), ticket.getDescription())
                .ifPresent(ticket::setAiSuggestion);

        tickets.save(ticket);

        notifier.notify(actor.id(), "TICKET_CREATED", "Ticket " + ticket.getReference() + " créé",
                "Votre demande a bien été enregistrée. L'assistant IA a préparé une piste de résolution.",
                ticket.getId(), ticket.getReference());
        try { audit.record(actor != null ? actor.id() : null, "TICKET_EVENT", "TICKET", null, "{}"); } catch (Exception ignored) {}

        return toResponse(ticket);
    }

    @Transactional(readOnly = true)
    public List<TicketResponse> list(Actor actor, TicketStatus status, TicketPriority priority,
                                     String query, boolean assignedToMe) {
        Specification<Ticket> spec = (root, cq, cb) -> {
            List<Predicate> predicates = new ArrayList<>();
            if (!actor.isStaff()) {
                predicates.add(cb.equal(root.get("createdById"), actor.id()));
            }
            if (status != null) {
                predicates.add(cb.equal(root.get("status"), status));
            }
            if (priority != null) {
                predicates.add(cb.equal(root.get("priority"), priority));
            }
            if (assignedToMe) {
                predicates.add(cb.equal(root.get("assignedToId"), actor.id()));
            }
            if (query != null && !query.isBlank()) {
                String like = "%" + query.trim().toLowerCase() + "%";
                predicates.add(cb.or(
                        cb.like(cb.lower(root.get("title")), like),
                        cb.like(cb.lower(root.get("description")), like),
                        cb.like(cb.lower(root.get("reference")), like)));
            }
            return cb.and(predicates.toArray(new Predicate[0]));
        };

        return tickets.findAll(spec, Sort.by(Sort.Direction.DESC, "createdAt")).stream()
                .map(this::toResponse)
                .toList();
    }

    @Transactional(readOnly = true)
    public TicketResponse get(UUID id, Actor actor) {
        Ticket ticket = requireTicket(id);
        assertCanRead(ticket, actor);
        return toResponse(ticket);
    }

    @Transactional
    public TicketResponse update(UUID id, UpdateTicketRequest request, Actor actor) {
        Ticket ticket = requireTicket(id);
        assertCanRead(ticket, actor);

        if (!actor.isStaff()) {
            boolean closingOwnTicket = request.status() == TicketStatus.CLOSED
                    && request.priority() == null
                    && request.assignedToId() == null
                    && request.resolutionNote() == null;
            if (!closingOwnTicket) {
                throw ApiException.forbidden("Seule la clôture de votre propre ticket est autorisée");
            }
        }

        if (request.status() != null) {
            TicketStatus previous = ticket.getStatus();
            ticket.setStatus(request.status());
            if (request.status() == TicketStatus.RESOLVED && ticket.getResolvedAt() == null) {
                ticket.setResolvedAt(Instant.now());
            }
            if (request.status() == TicketStatus.CLOSED && ticket.getResolvedAt() == null) {
                ticket.setResolvedAt(Instant.now());
            }
            if (request.status() == TicketStatus.OPEN || request.status() == TicketStatus.IN_PROGRESS) {
                ticket.setResolvedAt(null);
            }
            if (previous != request.status()) {
                notifier.notify(ticket.getCreatedById(), "TICKET_STATUS",
                        "Ticket " + ticket.getReference() + " : " + request.status().name(),
                        "Le statut de votre ticket a évolué de " + previous.name() + " vers "
                                + request.status().name() + ".", ticket.getId(), ticket.getReference());
        try { audit.record(actor != null ? actor.id() : null, "TICKET_EVENT", "TICKET", null, "{}"); } catch (Exception ignored) {}
            }
        }
        if (request.priority() != null) {
            ticket.setPriority(request.priority());
        }
        if (request.assignedToId() != null) {
            ticket.setAssignedToId(request.assignedToId());
            ticket.setAssignedToName(request.assignedToName());
            notifier.notify(request.assignedToId(), "TICKET_ASSIGNED",
                    "Nouveau ticket assigné : " + ticket.getReference(),
                    ticket.getTitle(), ticket.getId(), ticket.getReference());
        try { audit.record(actor != null ? actor.id() : null, "TICKET_EVENT", "TICKET", null, "{}"); } catch (Exception ignored) {}
        }
        if (request.resolutionNote() != null) {
            ticket.setResolutionNote(request.resolutionNote());
        }
        ticket.touch();
        return toResponse(ticket);
    }

    @Transactional
    public CommentResponse addComment(UUID ticketId, String content, Actor actor) {
        Ticket ticket = requireTicket(ticketId);
        assertCanRead(ticket, actor);
        TicketComment comment = new TicketComment();
        comment.setId(UUID.randomUUID());
        comment.setTicketId(ticketId);
        comment.setAuthorId(actor.id());
        comment.setAuthorName(actor.name());
        comment.setContent(content.trim());
        comment.setCreatedAt(Instant.now());
        comments.save(comment);
        ticket.touch();

        UUID notifyTarget = actor.id().equals(ticket.getCreatedById())
                ? ticket.getAssignedToId()
                : ticket.getCreatedById();
        if (notifyTarget != null) {
            notifier.notify(notifyTarget, "TICKET_COMMENT",
                    "Nouveau commentaire sur " + ticket.getReference(),
                    actor.name() + " a répondu au ticket.", ticketId, ticket.getReference());
        try { audit.record(actor != null ? actor.id() : null, "TICKET_EVENT", "TICKET", null, "{}"); } catch (Exception ignored) {}
        }
        return CommentResponse.from(comment);
    }

    @Transactional
    public CommentResponse updateComment(UUID ticketId, UUID commentId,
                                         UpdateCommentRequest request, Actor actor) {
        Ticket ticket = requireTicket(ticketId);
        assertCanRead(ticket, actor);
        TicketComment comment = requireComment(ticketId, commentId);
        assertCanManageComment(comment, actor);
        comment.setContent(request.content().trim());
        ticket.touch();
        return CommentResponse.from(comment);
    }

    @Transactional
    public void deleteComment(UUID ticketId, UUID commentId, Actor actor) {
        Ticket ticket = requireTicket(ticketId);
        assertCanRead(ticket, actor);
        TicketComment comment = requireComment(ticketId, commentId);
        assertCanManageComment(comment, actor);
        comments.delete(comment);
        ticket.touch();
    }

    @Transactional(readOnly = true)
    public List<CommentResponse> comments(UUID ticketId, Actor actor) {
        Ticket ticket = requireTicket(ticketId);
        assertCanRead(ticket, actor);
        return comments.findByTicketIdOrderByCreatedAtAsc(ticketId).stream()
                .map(CommentResponse::from)
                .toList();
    }

    @Transactional(readOnly = true)
    public Map<String, Object> stats() {
        List<Ticket> all = tickets.findAll();
        Map<String, Long> byStatus = new LinkedHashMap<>();
        for (TicketStatus status : TicketStatus.values()) {
            byStatus.put(status.name(), all.stream().filter(t -> t.getStatus() == status).count());
        }
        Map<String, Long> byPriority = new LinkedHashMap<>();
        for (TicketPriority priority : TicketPriority.values()) {
            byPriority.put(priority.name(), all.stream().filter(t -> t.getPriority() == priority).count());
        }
        double averageResolutionHours = all.stream()
                .filter(t -> t.getResolvedAt() != null)
                .mapToLong(t -> Duration.between(t.getCreatedAt(), t.getResolvedAt()).toMinutes())
                .average()
                .orElse(0) / 60.0;

        Map<String, Object> stats = new HashMap<>();
        stats.put("totalTickets", all.size());
        stats.put("byStatus", byStatus);
        stats.put("byPriority", byPriority);
        stats.put("averageResolutionHours", Math.round(averageResolutionHours * 100.0) / 100.0);
        return stats;
    }

    @Transactional
    public void delete(UUID id, Actor actor) {
        if (actor.role() != com.smartdesk.common.security.Role.ADMIN) {
            throw ApiException.forbidden("Suppression réservée aux administrateurs");
        }
        Ticket ticket = requireTicket(id);
        comments.deleteAll(comments.findByTicketIdOrderByCreatedAtAsc(ticket.getId()));
        tickets.delete(ticket);
    }

    private TicketResponse toResponse(Ticket ticket) {
        return TicketResponse.from(ticket, comments.countByTicketId(ticket.getId()));
    }

    private Ticket requireTicket(UUID id) {
        return tickets.findById(id).orElseThrow(() -> ApiException.notFound("Ticket introuvable"));
    }

    private TicketComment requireComment(UUID ticketId, UUID commentId) {
        return comments.findById(commentId)
                .filter(comment -> comment.getTicketId().equals(ticketId))
                .orElseThrow(() -> ApiException.notFound("Commentaire introuvable"));
    }

    private void assertCanManageComment(TicketComment comment, Actor actor) {
        if (!comment.getAuthorId().equals(actor.id())
                && actor.role() != com.smartdesk.common.security.Role.ADMIN) {
            throw ApiException.forbidden("Seul l'auteur ou un administrateur peut modifier ce commentaire");
        }
    }

    private void assertCanRead(Ticket ticket, Actor actor) {
        if (!actor.isStaff() && !ticket.getCreatedById().equals(actor.id())) {
            throw ApiException.forbidden("Accès non autorisé à ce ticket");
        }
    }

}
