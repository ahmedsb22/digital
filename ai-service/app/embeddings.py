"""Fournisseur d'embeddings : Ollama (mxbai-embed-large) avec repli déterministe hors ligne."""
from __future__ import annotations

import hashlib
import logging
import math
import re
import unicodedata

import httpx

from .config import settings

log = logging.getLogger(__name__)

STOPWORDS_FR = {
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "ou", "à", "au", "aux",
    "en", "dans", "par", "pour", "sur", "avec", "sans", "que", "qui", "quoi", "comment",
    "quel", "quelle", "quels", "quelles", "est", "sont", "être", "je", "tu", "il", "elle",
    "nous", "vous", "ils", "elles", "mon", "ma", "mes", "votre", "vos", "ce", "cet", "cette",
    "se", "sa", "son", "ses", "ne", "pas", "plus", "au", "fait", "faire", "puis", "peut",
}


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFD", text.lower())
    normalized = "".join(c for c in normalized if unicodedata.category(c) != "Mn")
    tokens = re.findall(r"[a-z0-9]+", normalized)
    return [t for t in tokens if len(t) > 2 and t not in STOPWORDS_FR]


class HashingEmbedder:
    """Repli sans dépendance : sac de mots + trigrammes de caractères, 1024 dimensions."""

    name = "hash:1024"

    def __init__(self, dim: int = settings.embed_dim):
        self.dim = dim

    def _feature_hashes(self, token: str) -> list[tuple[int, float]]:
        features: list[tuple[int, float]] = []
        padded = f"#{token}#"
        grams = [padded[i:i + 3] for i in range(max(1, len(padded) - 2))]
        for gram in grams:
            digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
            value = int.from_bytes(digest, "big")
            features.append((value % self.dim, 1.0 if value % 2 == 0 else -1.0))
        return features

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = [0.0] * self.dim
            for token in tokenize(text):
                for index, sign in self._feature_hashes(token):
                    vector[index] += sign
            vector = _normalize(vector)
            vectors.append(vector)
        return vectors


class OllamaEmbedder:
    def __init__(self, model: str = settings.embed_model, base_url: str = settings.ollama_url):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.name = f"ollama:{model}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        with httpx.Client(timeout=120.0) as client:
            for start in range(0, len(texts), settings.embedding_batch_size):
                batch = texts[start:start + settings.embedding_batch_size]
                vectors.extend(self._embed_batch(client, batch))
        return vectors

    def _embed_batch(self, client: httpx.Client, batch: list[str]) -> list[list[float]]:
        response = client.post(
            f"{self.base_url}/api/embed", json={"model": self.model, "input": batch}
        )
        if response.status_code == 404:
            # Compatibilité avec les anciennes versions d'Ollama
            return [self._legacy_embed(client, text) for text in batch]
        response.raise_for_status()
        payload = response.json()
        embeddings = payload.get("embeddings")
        if not embeddings:
            raise RuntimeError("Réponse d'embedding vide")
        return [list(map(float, vector)) for vector in embeddings]

    def _legacy_embed(self, client: httpx.Client, text: str) -> list[float]:
        response = client.post(
            f"{self.base_url}/api/embeddings", json={"model": self.model, "prompt": text}
        )
        response.raise_for_status()
        return list(map(float, response.json()["embedding"]))


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


class EmbeddingProvider:
    """Sélectionne Ollama si disponible, sinon bascule sur un embedding local haché."""

    def __init__(self) -> None:
        self._ollama: OllamaEmbedder | None = None
        self._fallback = HashingEmbedder()
        self._resolve()

    def _resolve(self) -> None:
        # Résout automatiquement l'hôte Ollama (IP Windows depuis WSL/Docker) :
        # le modèle d'embeddings par défaut reste `mxbai-embed-large`.
        from .net import ollama_candidates

        for base_url in ollama_candidates():
            candidate = OllamaEmbedder(base_url=base_url)
            try:
                vector = candidate.embed(["test de disponibilité"])[0]
                if len(vector) != settings.embed_dim:
                    raise RuntimeError(
                        f"Dimension inattendue {len(vector)} (attendu {settings.embed_dim})"
                    )
                self._ollama = candidate
                log.info("Embeddings Ollama actifs : %s (%s)", candidate.name, base_url)
                return
            except Exception as exc:
                log.debug("Ollama %s indisponible : %s", base_url, exc)
        log.warning(
            "Embeddings Ollama indisponibles, repli local %s", self._fallback.name
        )

    @property
    def name(self) -> str:
        if self._ollama is not None:
            return self._ollama.name
        return self._fallback.name

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self._ollama is not None:
            try:
                return self._ollama.embed(texts)
            except Exception as exc:
                log.warning("Échec Ollama embeddings, repli local : %s", exc)
                self._ollama = None
        return self._fallback.embed(texts)


provider = EmbeddingProvider()
