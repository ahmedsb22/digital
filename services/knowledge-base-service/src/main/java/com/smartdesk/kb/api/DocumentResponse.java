package com.smartdesk.kb.api;

import com.smartdesk.kb.domain.DocumentItem;
import com.smartdesk.kb.domain.DocumentStatus;

import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

public record DocumentResponse(
        UUID id,
        String title,
        String category,
        String originalFilename,
        String contentType,
        long sizeBytes,
        UUID uploadedById,
        String uploadedByName,
        DocumentStatus status,
        int chunkCount,
        String embeddingProvider,
        String errorMessage,
        Instant createdAt,
        Instant updatedAt
) implements Serializable {
    private static final long serialVersionUID = 1L;

    public static DocumentResponse from(DocumentItem document) {
        return new DocumentResponse(
                document.getId(),
                document.getTitle(),
                document.getCategory(),
                document.getOriginalFilename(),
                document.getContentType(),
                document.getSizeBytes(),
                document.getUploadedById(),
                document.getUploadedByName(),
                document.getStatus(),
                document.getChunkCount(),
                document.getEmbeddingProvider(),
                document.getErrorMessage(),
                document.getCreatedAt(),
                document.getUpdatedAt()
        );
    }
}
