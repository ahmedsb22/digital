package com.smartdesk.kb;

import com.smartdesk.kb.api.DocumentResponse;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {"app.storage.dir=target/test-storage", "app.seed.enabled=false"})
@EnabledIfEnvironmentVariable(named = "SMARTDESK_DB_IT", matches = "true")
class KnowledgeBaseFlowIT {

    @Autowired
    private TestRestTemplate rest;

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", () -> "jdbc:postgresql://"
                + env("DB_HOST", "127.0.0.1") + ":" + env("DB_PORT", "5432") + "/kb_db");
        registry.add("spring.datasource.username", () -> env("DB_USER", "postgres"));
        registry.add("spring.datasource.password", () -> env("DB_PASSWORD", ""));
    }

    @Test
    void agentUploadsMarkdownAndItGetsIndexed() {
        String content = """
                # Procédure de test d'intégration

                ## Contexte
                Cette procédure vérifie l'ingestion de bout en bout dans la base de connaissances.

                ## Étapes
                1. Ouvrir le portail SmartDesk.
                2. Se rendre dans la section Base de connaissances.
                3. Vérifier que le document est marqué comme indexé.

                ## Règles
                Le document doit être découpé en fragments puis vectorisé par le service IA.
                """;

        MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
        form.add("file", new ByteArrayResource(content.getBytes(StandardCharsets.UTF_8)) {
            @Override
            public String getFilename() {
                return "procedure-test-integration.md";
            }
        });
        form.add("title", "Procédure de test d'intégration");
        form.add("category", "GENERAL");

        HttpHeaders headers = identity();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);

        ResponseEntity<DocumentResponse> uploaded = rest.postForEntity("/api/kb/documents",
                new HttpEntity<>(form, headers), DocumentResponse.class);
        assertThat(uploaded.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        DocumentResponse document = uploaded.getBody();
        assertThat(document).isNotNull();
        assertThat(document.status().name()).isEqualTo("INDEXED");
        assertThat(document.chunkCount()).isPositive();
        assertThat(document.embeddingProvider()).isNotBlank();

        HttpHeaders jsonHeaders = identity();
        ResponseEntity<DocumentResponse> fetched = rest.exchange("/api/kb/documents/" + document.id(),
                HttpMethod.GET, new HttpEntity<>(jsonHeaders), DocumentResponse.class);
        assertThat(fetched.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(fetched.getBody().originalFilename()).isEqualTo("procedure-test-integration.md");

        ResponseEntity<Map> stats = rest.exchange("/api/kb/stats", HttpMethod.GET,
                new HttpEntity<>(jsonHeaders), Map.class);
        assertThat(stats.getBody()).containsKeys("totalDocuments", "indexed", "totalChunks");
        assertThat(((Number) stats.getBody().get("totalChunks")).intValue()).isGreaterThanOrEqualTo(document.chunkCount());

        ResponseEntity<Void> forbiddenDelete = rest.exchange("/api/kb/documents/" + document.id(),
                HttpMethod.DELETE, new HttpEntity<>(jsonHeaders), Void.class);
        assertThat(forbiddenDelete.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);

        HttpHeaders admin = identity();
        admin.set("X-User-Role", "ADMIN");
        ResponseEntity<Void> deleted = rest.exchange("/api/kb/documents/" + document.id(), HttpMethod.DELETE,
                new HttpEntity<>(admin), Void.class);
        assertThat(deleted.getStatusCode()).isEqualTo(HttpStatus.NO_CONTENT);
    }

    @Test
    void collaboratorCannotUploadDocuments() {
        MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
        form.add("file", new ByteArrayResource("test".getBytes(StandardCharsets.UTF_8)) {
            @Override
            public String getFilename() {
                return "test.txt";
            }
        });
        HttpHeaders headers = identity();
        headers.set("X-User-Role", "COLLABORATOR");
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);

        ResponseEntity<String> response = rest.postForEntity("/api/kb/documents",
                new HttpEntity<>(form, headers), String.class);
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);
    }

    private static HttpHeaders identity() {
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-User-Id", UUID.randomUUID().toString());
        headers.set("X-User-Name", "Agent Test");
        headers.set("X-User-Role", "AGENT");
        return headers;
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }
}
