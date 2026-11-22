package com.smartdesk.kb.service;

import com.smartdesk.kb.error.ApiException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.UUID;

@Service
public class StorageService {

    private final Path root;

    public StorageService(@Value("${app.storage.dir:./data/kb}") String directory) {
        this.root = Paths.get(directory).toAbsolutePath().normalize();
        try {
            Files.createDirectories(root);
        } catch (IOException e) {
            throw new IllegalStateException("Impossible de créer le répertoire de stockage " + root, e);
        }
    }

    public String store(UUID id, String originalFilename, byte[] bytes) {
        String extension = "";
        int dot = originalFilename == null ? -1 : originalFilename.lastIndexOf('.');
        if (dot >= 0) {
            extension = originalFilename.substring(dot).toLowerCase();
        }
        String storedFilename = id + extension;
        try {
            Files.write(root.resolve(storedFilename), bytes);
            return storedFilename;
        } catch (IOException e) {
            throw new IllegalStateException("Échec de l'écriture du fichier", e);
        }
    }

    public byte[] load(String storedFilename) {
        try {
            return Files.readAllBytes(root.resolve(storedFilename));
        } catch (IOException e) {
            throw ApiException.notFound("Fichier introuvable sur le stockage");
        }
    }

    public Path path(String storedFilename) {
        return root.resolve(storedFilename);
    }

    public void delete(String storedFilename) {
        try {
            Files.deleteIfExists(root.resolve(storedFilename));
        } catch (IOException ignored) {
            // suppression best effort
        }
    }
}
