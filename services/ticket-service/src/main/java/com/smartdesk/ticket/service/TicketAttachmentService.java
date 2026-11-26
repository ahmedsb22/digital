package com.smartdesk.ticket.service;

import com.smartdesk.ticket.api.AttachmentResponse;
import com.smartdesk.ticket.domain.TicketAttachment;
import com.smartdesk.ticket.domain.TicketAttachmentRepository;
import com.smartdesk.ticket.error.ApiException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;

@Service
public class TicketAttachmentService {

    private static final long MAX_BYTES = 10L * 1024 * 1024;
    private static final Set<String> ALLOWED = Set.of(
            ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp",
            ".txt", ".md", ".csv", ".docx", ".xlsx", ".zip");

    private final TicketAttachmentRepository attachments;
    private final TicketService tickets;

    @Value("${app.storage.attachments-dir:./data/attachments}")
    private String attachmentsDir;

    public TicketAttachmentService(TicketAttachmentRepository attachments, TicketService tickets) {
        this.attachments = attachments;
        this.tickets = tickets;
    }

    @Transactional
    public AttachmentResponse upload(UUID ticketId, MultipartFile file, Actor actor) {
        tickets.get(ticketId, actor); // vérifie l'accès au ticket (propriétaire ou support)
        if (file == null || file.isEmpty()) {
            throw ApiException.badRequest("Fichier vide");
        }
        if (file.getSize() > MAX_BYTES) {
            throw ApiException.badRequest("Pièce jointe trop volumineuse (10 Mo maximum)");
        }

        String original = safeName(file.getOriginalFilename());
        String extension = extensionOf(original);
        if (!ALLOWED.contains(extension)) {
            throw ApiException.badRequest("Type de fichier non autorisé : " + extension);
        }

        String stored = UUID.randomUUID() + extension;
        Path directory = root().resolve(ticketId.toString()).normalize();
        Path target = directory.resolve(stored).normalize();
        if (!target.startsWith(root())) {
            throw ApiException.forbidden("Chemin de stockage invalide");
        }
        try {
            Files.createDirectories(directory);
            file.transferTo(target.toFile());
        } catch (IOException exc) {
            throw ApiException.badRequest("Écriture de la pièce jointe impossible");
        }

        TicketAttachment entity = new TicketAttachment();
        entity.setId(UUID.randomUUID());
        entity.setTicketId(ticketId);
        entity.setStoredName(stored);
        entity.setOriginalName(original);
        entity.setContentType(file.getContentType());
        entity.setSizeBytes(file.getSize());
        entity.setUploadedBy(actor.id());
        attachments.save(entity);
        return AttachmentResponse.from(entity);
    }

    @Transactional(readOnly = true)
    public List<AttachmentResponse> list(UUID ticketId, Actor actor) {
        tickets.get(ticketId, actor);
        return attachments.findByTicketIdOrderByCreatedAtAsc(ticketId)
                .stream().map(AttachmentResponse::from).toList();
    }

    @Transactional(readOnly = true)
    public Downloaded download(UUID ticketId, UUID attachmentId, Actor actor) {
        tickets.get(ticketId, actor);
        TicketAttachment entity = require(ticketId, attachmentId);
        Path target = root().resolve(ticketId.toString())
                .resolve(entity.getStoredName()).normalize();
        if (!target.startsWith(root()) || !Files.isRegularFile(target)) {
            throw ApiException.notFound("Pièce jointe introuvable");
        }
        return new Downloaded(new FileSystemResource(target), AttachmentResponse.from(entity));
    }

    @Transactional
    public void delete(UUID ticketId, UUID attachmentId, Actor actor) {
        tickets.get(ticketId, actor);
        TicketAttachment entity = require(ticketId, attachmentId);
        if (!entity.getUploadedBy().equals(actor.id()) && !actor.isStaff()) {
            throw ApiException.forbidden("Seul l'auteur ou le support peut supprimer cette pièce jointe");
        }
        attachments.delete(entity);
        try {
            Files.deleteIfExists(root().resolve(ticketId.toString()).resolve(entity.getStoredName()));
        } catch (IOException ignored) {
            // La métadonnée est supprimée ; un fichier orphelin sera purgé par le script RGPD.
        }
    }

    private TicketAttachment require(UUID ticketId, UUID attachmentId) {
        return attachments.findByIdAndTicketId(attachmentId, ticketId)
                .orElseThrow(() -> ApiException.notFound("Pièce jointe introuvable"));
    }

    private Path root() {
        return Paths.get(attachmentsDir).toAbsolutePath().normalize();
    }

    private static String safeName(String name) {
        String candidate = (name == null || name.isBlank()) ? "fichier" : name;
        String cleaned = Paths.get(candidate).getFileName().toString()
                .replaceAll("[\\r\\n\\t]", "_");
        return cleaned.length() > 255 ? cleaned.substring(cleaned.length() - 255) : cleaned;
    }

    private static String extensionOf(String name) {
        int dot = name.lastIndexOf('.');
        return dot < 0 ? "" : name.substring(dot).toLowerCase(Locale.ROOT);
    }

    public record Downloaded(Resource resource, AttachmentResponse metadata) {
    }
}
