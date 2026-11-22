package com.smartdesk.kb.domain;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.UUID;

public interface DocumentRepository extends JpaRepository<DocumentItem, UUID> {

    List<DocumentItem> findAllByOrderByCreatedAtDesc();

    long countByStatus(DocumentStatus status);

    long countByCategory(String category);
}
