"""Découpage « sentence-aware » des documents, respectant les sections Markdown."""
from __future__ import annotations

import re
from dataclasses import dataclass

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀÂÄÉÈÊËÎÏÔÖÙÛÜÇ0-9])")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)


@dataclass(frozen=True)
class Chunk:
    index: int
    content: str


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_sections(text: str) -> list[str]:
    """Conserve le titre de section avec son contenu pour préserver le contexte."""
    matches = list(HEADING.finditer(text))
    if not matches:
        return [text]
    sections: list[str] = []
    for position, match in enumerate(matches):
        start = match.start()
        end = matches[position + 1].start() if position + 1 < len(matches) else len(text)
        sections.append(text[start:end].strip())
    if matches[0].start() > 0:
        preamble = text[: matches[0].start()].strip()
        if preamble:
            sections.insert(0, preamble)
    return sections


def chunk_text(text: str, max_chars: int = 700, overlap_sentences: int = 1) -> list[Chunk]:
    """Découpe le texte en morceaux d'environ max_chars, sans couper les phrases."""
    normalized = normalize_text(text)
    if not normalized:
        return []

    chunks: list[str] = []
    for section in split_sections(normalized):
        sentences = [s.strip() for s in SENTENCE_SPLIT.split(section) if s.strip()]
        # Une section très longue sans ponctuation forte est découpée par paragraphes.
        if len(sentences) == 1 and len(sentences[0]) > max_chars * 2:
            sentences = [p.strip() for p in section.split("\n\n") if p.strip()]

        current: list[str] = []
        current_length = 0
        for sentence in sentences:
            if current and current_length + len(sentence) + 1 > max_chars:
                chunks.append(" ".join(current))
                current = current[-overlap_sentences:] if overlap_sentences > 0 else []
                current_length = sum(len(s) + 1 for s in current)
            current.append(sentence)
            current_length += len(sentence) + 1
        if current:
            chunks.append(" ".join(current))

    return [Chunk(index=i, content=c.strip()) for i, c in enumerate(chunks) if c.strip()]
