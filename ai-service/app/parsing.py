"""Extraction de texte à partir des formats supportés par la base de connaissances."""
from __future__ import annotations

import io
import logging
import re
from html.parser import HTMLParser

log = logging.getLogger(__name__)


class _HtmlTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style"}:
            self._skip = True
        if tag in {"p", "br", "div", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)

    def text(self) -> str:
        return " ".join("".join(self.parts).split())


def extract_text(filename: str, content_type: str | None, data: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith(".pdf") or (content_type or "").startswith("application/pdf"):
        return _extract_pdf(data)
    if name.endswith(".docx") or "wordprocessingml" in (content_type or ""):
        return _extract_docx(data)
    if name.endswith((".html", ".htm")) or "html" in (content_type or ""):
        return _extract_html(data)
    return data.decode("utf-8", errors="ignore")


def _extract_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n\n".join(pages)


def _extract_docx(data: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(data))
    parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _extract_html(data: bytes) -> str:
    parser = _HtmlTextExtractor()
    parser.feed(data.decode("utf-8", errors="ignore"))
    return re.sub(r"\n{3,}", "\n\n", parser.text())
