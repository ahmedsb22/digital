package com.smartdesk.ticket.api;

import com.smartdesk.common.security.Role;
import com.smartdesk.common.web.SecurityHeaders;
import com.smartdesk.ticket.service.TicketAttachmentService;
import com.smartdesk.ticket.domain.TicketPriority;
import com.smartdesk.ticket.domain.TicketStatus;
import com.smartdesk.ticket.service.Actor;
import com.smartdesk.ticket.service.TicketService;
import jakarta.validation.Valid;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.core.io.Resource;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/tickets")
public class TicketController {

    private final TicketService ticketService;
    private final TicketAttachmentService attachments;

    public TicketController(TicketService ticketService,
                            TicketAttachmentService attachments) {
        this.ticketService = ticketService;
        this.attachments = attachments;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public TicketResponse create(@Valid @RequestBody CreateTicketRequest request,
                                 @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                 @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                 @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                 @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return ticketService.create(request, new Actor(userId, email, name, role));
    }

    @GetMapping
    public List<TicketResponse> list(@RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                     @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                     @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                     @RequestHeader(SecurityHeaders.USER_ROLE) Role role,
                                     @RequestParam(required = false) TicketStatus status,
                                     @RequestParam(required = false) TicketPriority priority,
                                     @RequestParam(required = false) String q,
                                     @RequestParam(defaultValue = "false") boolean assignedToMe) {
        return ticketService.list(new Actor(userId, email, name, role), status, priority, q, assignedToMe);
    }

    @GetMapping("/stats")
    public Map<String, Object> stats(@RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        if (role == Role.COLLABORATOR) {
            throw com.smartdesk.ticket.error.ApiException.forbidden("Statistiques réservées au support");
        }
        return ticketService.stats();
    }

    @GetMapping("/{id}")
    public TicketResponse get(@PathVariable UUID id,
                              @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                              @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                              @RequestHeader(SecurityHeaders.USER_NAME) String name,
                              @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return ticketService.get(id, new Actor(userId, email, name, role));
    }

    @PatchMapping("/{id}")
    public TicketResponse update(@PathVariable UUID id,
                                 @Valid @RequestBody UpdateTicketRequest request,
                                 @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                 @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                 @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                 @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return ticketService.update(id, request, new Actor(userId, email, name, role));
    }

    @GetMapping("/{id}/comments")
    public List<CommentResponse> comments(@PathVariable UUID id,
                                          @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                          @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                          @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                          @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return ticketService.comments(id, new Actor(userId, email, name, role));
    }

    @PostMapping("/{id}/comments")
    @ResponseStatus(HttpStatus.CREATED)
    public CommentResponse addComment(@PathVariable UUID id,
                                      @Valid @RequestBody CommentRequest request,
                                      @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                      @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                      @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                      @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return ticketService.addComment(id, request.content(), new Actor(userId, email, name, role));
    }

    @PatchMapping("/{ticketId}/comments/{commentId}")
    public CommentResponse updateComment(@PathVariable UUID ticketId,
                                         @PathVariable UUID commentId,
                                         @Valid @RequestBody UpdateCommentRequest request,
                                         @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                         @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                         @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                         @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return ticketService.updateComment(ticketId, commentId, request,
                new Actor(userId, email, name, role));
    }

    @DeleteMapping("/{ticketId}/comments/{commentId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void deleteComment(@PathVariable UUID ticketId,
                              @PathVariable UUID commentId,
                              @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                              @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                              @RequestHeader(SecurityHeaders.USER_NAME) String name,
                              @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        ticketService.deleteComment(ticketId, commentId,
                new Actor(userId, email, name, role));
    }

    @PostMapping("/{id}/attachments")
    @ResponseStatus(HttpStatus.CREATED)
    public AttachmentResponse uploadAttachment(@PathVariable UUID id,
                                               @RequestPart("file") MultipartFile file,
                                               @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                               @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                               @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                               @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return attachments.upload(id, file, new Actor(userId, email, name, role));
    }

    @GetMapping("/{id}/attachments")
    public List<AttachmentResponse> listAttachments(@PathVariable UUID id,
                                                    @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                                    @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                                    @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                                    @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return attachments.list(id, new Actor(userId, email, name, role));
    }

    @GetMapping("/{id}/attachments/{attachmentId}")
    public ResponseEntity<Resource> downloadAttachment(@PathVariable UUID id,
                                                       @PathVariable UUID attachmentId,
                                                       @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                                       @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                                       @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                                       @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        TicketAttachmentService.Downloaded file = attachments.download(
                id, attachmentId, new Actor(userId, email, name, role));
        MediaType type;
        try {
            type = MediaType.parseMediaType(file.metadata().contentType());
        } catch (Exception ignored) {
            type = MediaType.APPLICATION_OCTET_STREAM;
        }
        String disposition = ContentDisposition.attachment()
                .filename(file.metadata().filename(), StandardCharsets.UTF_8)
                .build().toString();
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, disposition)
                .contentType(type)
                .contentLength(file.metadata().size())
                .body(file.resource());
    }

    @DeleteMapping("/{id}/attachments/{attachmentId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void deleteAttachment(@PathVariable UUID id,
                                 @PathVariable UUID attachmentId,
                                 @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                 @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                                 @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                 @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        attachments.delete(id, attachmentId, new Actor(userId, email, name, role));
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable UUID id,
                       @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                       @RequestHeader(SecurityHeaders.USER_EMAIL) String email,
                       @RequestHeader(SecurityHeaders.USER_NAME) String name,
                       @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        ticketService.delete(id, new Actor(userId, email, name, role));
    }
}
