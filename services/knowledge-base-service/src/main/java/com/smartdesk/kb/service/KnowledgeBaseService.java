package com.smartdesk.kb.service;

import com.smartdesk.common.security.Role;
import com.smartdesk.kb.api.DocumentResponse;
import com.smartdesk.kb.api.UpdateDocumentRequest;
import com.smartdesk.kb.domain.DocumentItem;
import com.smartdesk.kb.domain.DocumentRepository;
import com.smartdesk.kb.domain.DocumentStatus;
import com.smartdesk.kb.error.ApiException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@Service
public class KnowledgeBaseService {

    private static final Logger log = LoggerFactory.getLogger(KnowledgeBaseService.class);
    private static final long MAX_SIZE_BYTES = 20 * 1024 * 1024;
    private static final Set<String> ALLOWED_EXTENSIONS = Set.of(".pdf", ".docx", ".txt", ".md", ".html", ".htm");

    private final DocumentRepository documents;
    private final StorageService storage;
    private final IngestionClient ingestionClient;

    public KnowledgeBaseService(DocumentRepository documents, StorageService storage,
                                IngestionClient ingestionClient) {
        this.documents = documents;
        this.storage = storage;
        this.ingestionClient = ingestionClient;
    }

    @Transactional
    @CacheEvict(cacheNames = {"kbDocuments", "kbStats"}, allEntries = true)
    public DocumentResponse upload(MultipartFile file, String title, String category, Actor actor) {
        if (file == null || file.isEmpty()) {
            throw ApiException.badRequest("Le fichier est obligatoire");
        }
        if (file.getSize() > MAX_SIZE_BYTES) {
            throw ApiException.badRequest("Le fichier dépasse la limite de 20 Mo");
        }
        String originalFilename = file.getOriginalFilename() == null ? "document" : file.getOriginalFilename();
        byte[] bytes;
        try {
            bytes = file.getBytes();
        } catch (IOException e) {
            throw ApiException.badRequest("Lecture du fichier impossible");
        }
        return storeAndIndex(bytes, originalFilename, file.getContentType(), title, category, actor);
    }

    @Transactional
    @CacheEvict(cacheNames = {"kbDocuments", "kbStats"}, allEntries = true)
    public DocumentResponse storeAndIndex(byte[] bytes, String originalFilename, String contentType,
                                          String title, String category, Actor actor) {
        if (actor.role() != Role.ADMIN && actor.role() != Role.AGENT) {
            throw ApiException.forbidden("Seuls les agents et administrateurs peuvent alimenter la base");
        }
        String extension = extensionOf(originalFilename);
        if (!ALLOWED_EXTENSIONS.contains(extension)) {
            throw ApiException.badRequest("Format non supporté. Formats acceptés : PDF, DOCX, TXT, MD, HTML");
        }

        DocumentItem document = new DocumentItem();
        document.setId(UUID.randomUUID());
        document.setTitle((title == null || title.isBlank()) ? originalFilename : title.trim());
        document.setCategory((category == null || category.isBlank()) ? "GENERAL" : category.trim().toUpperCase(Locale.ROOT));
        document.setOriginalFilename(originalFilename);
        document.setContentType(contentType);
        document.setSizeBytes(bytes.length);
        document.setUploadedById(actor.id());
        document.setUploadedByName(actor.name());
        document.setStatus(DocumentStatus.PENDING);
        document.setChunkCount(0);
        document.setCreatedAt(Instant.now());
        document.setUpdatedAt(Instant.now());
        document.setStoredFilename(storage.store(document.getId(), originalFilename, bytes));
        // ID affecté manuellement : save() passe par merge() et renvoie une copie managée.
        document = documents.save(document);

        index(document, bytes);
        return DocumentResponse.from(document);
    }

    public void index(DocumentItem document, byte[] bytes) {
        try {
            IngestionClient.IngestionResult result = ingestionClient.ingest(
                    document.getId(), document.getTitle(), document.getCategory(),
                    document.getOriginalFilename(), document.getContentType(), bytes);
            document.setStatus(DocumentStatus.INDEXED);
            document.setChunkCount(result.chunks());
            document.setEmbeddingProvider(result.provider());
            document.setErrorMessage(null);
        } catch (Exception ex) {
            log.warn("Ingestion échouée pour {} : {}", document.getId(), ex.getMessage());
            document.setStatus(DocumentStatus.FAILED);
            document.setErrorMessage(truncate(ex.getMessage()));
        }
        document.setUpdatedAt(Instant.now());
    }

    @Transactional(readOnly = true)
    @Cacheable(cacheNames = "kbDocuments", key = "'all'")
    public List<DocumentResponse> list() {
        return documents.findAllByOrderByCreatedAtDesc().stream().map(DocumentResponse::from).toList();
    }

    @Transactional(readOnly = true)
    public DocumentResponse get(UUID id) {
        return DocumentResponse.from(require(id));
    }

    @Transactional
    @CacheEvict(cacheNames = {"kbDocuments", "kbStats"}, allEntries = true)
    public DocumentResponse updateMetadata(UUID id, UpdateDocumentRequest request, Actor actor) {
        if (actor.role() != Role.ADMIN && actor.role() != Role.AGENT) {
            throw ApiException.forbidden("Action réservée au support");
        }
        DocumentItem document = require(id);
        document.setTitle(request.title().trim());
        document.setCategory(request.category().trim().toUpperCase(Locale.ROOT));
        document.setUpdatedAt(Instant.now());
        ingestionClient.updateMetadata(document.getId(), document.getTitle(), document.getCategory());
        return DocumentResponse.from(document);
    }

    @Transactional(readOnly = true)
    public byte[] download(UUID id) {
        DocumentItem document = require(id);
        return storage.load(document.getStoredFilename());
    }

    @Transactional(readOnly = true)
    public DocumentItem requireDocument(UUID id) {
        return require(id);
    }

    @Transactional
    @CacheEvict(cacheNames = {"kbDocuments", "kbStats"}, allEntries = true)
    public DocumentResponse reindex(UUID id, Actor actor) {
        if (actor.role() != Role.ADMIN && actor.role() != Role.AGENT) {
            throw ApiException.forbidden("Action réservée au support");
        }
        DocumentItem document = require(id);
        byte[] bytes = storage.load(document.getStoredFilename());
        document.setStatus(DocumentStatus.PENDING);
        index(document, bytes);
        return DocumentResponse.from(document);
    }

    @Transactional
    @CacheEvict(cacheNames = {"kbDocuments", "kbStats"}, allEntries = true)
    public void delete(UUID id, Actor actor) {
        if (actor.role() != Role.ADMIN) {
            throw ApiException.forbidden("Suppression réservée aux administrateurs");
        }
        DocumentItem document = require(id);
        ingestionClient.deleteDocument(document.getId());
        storage.delete(document.getStoredFilename());
        documents.delete(document);
    }

    @Transactional(readOnly = true)
    @Cacheable(cacheNames = "kbStats", key = "'all'")
    public Map<String, Object> stats() {
        List<DocumentItem> all = documents.findAll();
        Map<String, Object> stats = new LinkedHashMap<>();
        stats.put("totalDocuments", all.size());
        stats.put("indexed", documents.countByStatus(DocumentStatus.INDEXED));
        stats.put("pending", documents.countByStatus(DocumentStatus.PENDING));
        stats.put("failed", documents.countByStatus(DocumentStatus.FAILED));
        stats.put("totalChunks", all.stream().mapToInt(DocumentItem::getChunkCount).sum());
        return stats;
    }

    private DocumentItem require(UUID id) {
        return documents.findById(id).orElseThrow(() -> ApiException.notFound("Document introuvable"));
    }

    private String extensionOf(String filename) {
        int dot = filename.lastIndexOf('.');
        return dot < 0 ? "" : filename.substring(dot).toLowerCase(Locale.ROOT);
    }

    private String truncate(String message) {
        if (message == null) {
            return "Erreur inconnue lors de l'indexation";
        }
        return message.length() > 1000 ? message.substring(0, 1000) : message;
    }
}
