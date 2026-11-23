package com.smartdesk.kb.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

import java.util.Map;
import java.util.UUID;

@Component
public class IngestionClient {

    private static final Logger log = LoggerFactory.getLogger(IngestionClient.class);

    private final RestClient client;

    public IngestionClient(RestClient.Builder builder,
                           @Value("${app.ai.url:http://localhost:8000}") String aiUrl) {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(3000);
        factory.setReadTimeout(180000);
        this.client = builder.baseUrl(aiUrl).requestFactory(factory).build();
    }

    @SuppressWarnings("unchecked")
    public IngestionResult ingest(UUID docId, String title, String category, String filename,
                                  String contentType, byte[] bytes) {
        MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
        form.add("doc_id", docId.toString());
        form.add("title", title);
        form.add("category", category);
        form.add("filename", filename);
        form.add("content_type", contentType == null ? MediaType.APPLICATION_OCTET_STREAM_VALUE : contentType);

        ByteArrayResource resource = new ByteArrayResource(bytes) {
            @Override
            public String getFilename() {
                return filename;
            }
        };
        form.add("file", resource);

        Map<String, Object> response = client.post()
                .uri("/api/ai/ingest")
                .contentType(MediaType.MULTIPART_FORM_DATA)
                .body(form)
                .retrieve()
                .body(Map.class);

        if (response == null) {
            throw new IllegalStateException("Réponse vide du service IA");
        }
        int chunks = ((Number) response.getOrDefault("chunks", 0)).intValue();
        String provider = String.valueOf(response.getOrDefault("provider", "unknown"));
        return new IngestionResult(chunks, provider);
    }

    public void updateMetadata(UUID docId, String title, String category) {
        try {
            client.patch()
                    .uri("/api/ai/documents/{id}", docId)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(Map.of("title", title, "category", category))
                    .retrieve()
                    .toBodilessEntity();
        } catch (Exception ex) {
            log.warn("Mise à jour des métadonnées IA impossible pour {} : {}", docId, ex.getMessage());
        }
    }

    public void deleteDocument(UUID docId) {
        try {
            client.delete().uri("/api/ai/documents/{id}", docId).retrieve().toBodilessEntity();
        } catch (Exception ex) {
            log.warn("Suppression des chunks impossible pour {} : {}", docId, ex.getMessage());
        }
    }

    public boolean isReady() {
        try {
            Map<?, ?> health = client.get().uri("/api/ai/health").retrieve().body(Map.class);
            return health != null && "ok".equals(String.valueOf(health.get("status")));
        } catch (Exception ex) {
            return false;
        }
    }

    public record IngestionResult(int chunks, String provider) {
    }
}
