package com.smartdesk.kb.api;

import com.smartdesk.common.security.Role;
import com.smartdesk.common.web.SecurityHeaders;
import com.smartdesk.kb.domain.DocumentItem;
import com.smartdesk.kb.service.Actor;
import com.smartdesk.kb.service.KnowledgeBaseService;
import jakarta.validation.Valid;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/kb")
public class KnowledgeBaseController {

    private final KnowledgeBaseService service;

    public KnowledgeBaseController(KnowledgeBaseService service) {
        this.service = service;
    }

    @PostMapping(value = "/documents", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    public DocumentResponse upload(@RequestParam("file") MultipartFile file,
                                   @RequestParam(required = false) String title,
                                   @RequestParam(required = false) String category,
                                   @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                   @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                   @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return service.upload(file, title, category, new Actor(userId, name, role));
    }

    @GetMapping("/documents")
    public List<DocumentResponse> list() {
        return service.list();
    }

    @GetMapping("/documents/{id}")
    public DocumentResponse get(@PathVariable UUID id) {
        return service.get(id);
    }

    @PatchMapping("/documents/{id}")
    public DocumentResponse updateMetadata(@PathVariable UUID id,
                                           @Valid @RequestBody UpdateDocumentRequest request,
                                           @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                           @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                           @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return service.updateMetadata(id, request, new Actor(userId, name, role));
    }

    @GetMapping("/documents/{id}/download")
    public ResponseEntity<byte[]> download(@PathVariable UUID id) {
        DocumentItem document = service.requireDocument(id);
        byte[] content = service.download(id);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentDisposition(ContentDisposition.attachment()
                .filename(document.getOriginalFilename(), StandardCharsets.UTF_8)
                .build());
        headers.setContentType(MediaType.APPLICATION_OCTET_STREAM);
        return new ResponseEntity<>(content, headers, HttpStatus.OK);
    }

    @PostMapping("/documents/{id}/reindex")
    public DocumentResponse reindex(@PathVariable UUID id,
                                    @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                                    @RequestHeader(SecurityHeaders.USER_NAME) String name,
                                    @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        return service.reindex(id, new Actor(userId, name, role));
    }

    @DeleteMapping("/documents/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable UUID id,
                       @RequestHeader(SecurityHeaders.USER_ID) UUID userId,
                       @RequestHeader(SecurityHeaders.USER_NAME) String name,
                       @RequestHeader(SecurityHeaders.USER_ROLE) Role role) {
        service.delete(id, new Actor(userId, name, role));
    }

    @GetMapping("/stats")
    public Map<String, Object> stats() {
        return service.stats();
    }
}
