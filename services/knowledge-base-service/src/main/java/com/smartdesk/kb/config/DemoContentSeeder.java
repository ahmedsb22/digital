package com.smartdesk.kb.config;

import com.smartdesk.common.security.Role;
import com.smartdesk.kb.domain.DocumentRepository;
import com.smartdesk.kb.service.Actor;
import com.smartdesk.kb.service.IngestionClient;
import com.smartdesk.kb.service.KnowledgeBaseService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.CommandLineRunner;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;

import java.io.InputStream;
import java.util.List;
import java.util.UUID;

/**
 * Charge des documents de démonstration dans la base de connaissances au premier démarrage.
 * L'ingestion est réessayée tant que le service IA n'est pas disponible.
 */
@Component
public class DemoContentSeeder implements CommandLineRunner {

    private static final Logger log = LoggerFactory.getLogger(DemoContentSeeder.class);

    private static final List<DemoDoc> DEMO_DOCS = List.of(
            new DemoDoc("reinitialisation-mot-de-passe.md", "Procédure de réinitialisation du mot de passe", "ACCESS"),
            new DemoDoc("connexion-vpn.md", "Connexion au VPN d'entreprise", "NETWORK"),
            new DemoDoc("configuration-email.md", "Configuration de la messagerie Outlook", "EMAIL"),
            new DemoDoc("imprimante-scanner.md", "Installation d'une imprimante et du scanner", "HARDWARE"),
            new DemoDoc("installation-logiciels.md", "Demande d'installation de logiciels", "SOFTWARE")
    );

    private final DocumentRepository documents;
    private final KnowledgeBaseService knowledgeBaseService;
    private final IngestionClient ingestionClient;
    private final boolean enabled;

    public DemoContentSeeder(DocumentRepository documents, KnowledgeBaseService knowledgeBaseService,
                             IngestionClient ingestionClient,
                             @Value("${app.seed.enabled:true}") boolean enabled) {
        this.documents = documents;
        this.knowledgeBaseService = knowledgeBaseService;
        this.ingestionClient = ingestionClient;
        this.enabled = enabled;
    }

    @Override
    public void run(String... args) {
        if (!enabled) {
            return;
        }
        Thread worker = new Thread(this::seed, "demo-kb-seeder");
        worker.setDaemon(true);
        worker.start();
    }

    private void seed() {
        try {
            if (documents.count() > 0) {
                return;
            }
            waitForAi();
            Actor system = new Actor(UUID.randomUUID(), "SmartDesk System", Role.ADMIN);
            for (DemoDoc demo : DEMO_DOCS) {
                ClassPathResource resource = new ClassPathResource("demo-docs/" + demo.filename());
                if (!resource.exists()) {
                    continue;
                }
                try (InputStream in = resource.getInputStream()) {
                    byte[] bytes = in.readAllBytes();
                    var document = knowledgeBaseService.storeAndIndex(bytes, demo.filename(), "text/markdown",
                            demo.title(), demo.category(), system);
                    log.info("Document de démonstration ingéré : {} ({} chunks, statut {})",
                            demo.title(), document.chunkCount(), document.status());
                } catch (Exception ex) {
                    log.warn("Ingestion du document de démonstration {} impossible : {}", demo.filename(), ex.getMessage());
                }
            }
        } catch (Exception ex) {
            log.warn("Initialisation de la base de connaissances ignorée : {}", ex.getMessage());
        }
    }

    private void waitForAi() throws InterruptedException {
        for (int attempt = 1; attempt <= 30; attempt++) {
            if (ingestionClient.isReady()) {
                return;
            }
            Thread.sleep(2000);
        }
        log.warn("Le service IA n'a pas répondu dans le délai imparti, ingestion différée");
    }

    private record DemoDoc(String filename, String title, String category) {
    }
}
