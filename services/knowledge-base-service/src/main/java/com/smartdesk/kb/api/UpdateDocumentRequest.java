package com.smartdesk.kb.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateDocumentRequest(
        @NotBlank @Size(max = 250) String title,
        @NotBlank @Size(max = 80) String category
) {
}
