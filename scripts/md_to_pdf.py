"""Convertit un Markdown simple en PDF professionnel via Chrome headless.

Sans dépendance Python : gère les titres, paragraphes, listes, tableaux,
citations, blocs de code, gras/italique, code inline, liens et cases à cocher.
Pensé pour les dossiers de soutenance et la documentation imprimable.

Usage :
    python scripts/md_to_pdf.py SOUTENANCE.md SOUTENANCE.pdf
    python scripts/md_to_pdf.py SOUTENANCE.md --html .run/soutenance.html
"""
from __future__ import annotations

import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
* { box-sizing: border-box; }
body {
  font-family: "Segoe UI", Calibri, Arial, sans-serif;
  font-size: 10.5pt; line-height: 1.48; color: #1f2937;
  margin: 0; padding: 0;
}
h1 {
  font-size: 25pt; line-height: 1.15; color: #0f172a;
  margin: 0 0 4pt 0; padding-bottom: 8pt;
  border-bottom: 3pt solid #2563eb; letter-spacing: -0.3pt;
}
h1 + p { font-size: 12.5pt; color: #475569; margin-top: 0; }
h2 {
  font-size: 15pt; color: #1d4ed8; margin: 20pt 0 7pt 0;
  padding-bottom: 3pt; border-bottom: 1pt solid #dbeafe;
  page-break-after: avoid;
}
h3 {
  font-size: 12pt; color: #0f172a; margin: 14pt 0 5pt 0;
  page-break-after: avoid;
}
h4 { font-size: 11pt; color: #334155; margin: 12pt 0 4pt 0; }
p { margin: 0 0 7pt 0; orphans: 2; widows: 2; }
strong { color: #0f172a; }
a { color: #1d4ed8; text-decoration: none; }
code {
  font-family: Consolas, "Cascadia Mono", monospace;
  font-size: 8.8pt; background: #f1f5f9; color: #0f172a;
  padding: 1pt 3.5pt; border-radius: 2pt;
}
pre {
  background: #0f172a; color: #e2e8f0;
  padding: 9pt 11pt; border-radius: 4pt;
  font-size: 8.4pt; line-height: 1.45;
  white-space: pre-wrap; word-break: break-word;
  page-break-inside: avoid; margin: 7pt 0 10pt 0;
}
pre code { background: transparent; color: inherit; padding: 0; font-size: inherit; }
blockquote {
  margin: 8pt 0 10pt 0; padding: 8pt 12pt;
  border-left: 4pt solid #2563eb; background: #f8fafc;
  color: #334155; page-break-inside: avoid;
}
blockquote p { margin: 0; }
table {
  width: 100%; border-collapse: collapse;
  margin: 8pt 0 12pt 0; font-size: 8.9pt;
}
th {
  background: #eff6ff; color: #1e3a8a; text-align: left;
  border: 0.6pt solid #cbd5e1; padding: 5pt 6pt;
}
td {
  border: 0.6pt solid #cbd5e1; padding: 4.5pt 6pt;
  vertical-align: top;
}
tr { page-break-inside: avoid; }
hr { border: none; border-top: 0.8pt solid #e2e8f0; margin: 14pt 0; }
ul, ol { margin: 3pt 0 8pt 0; padding-left: 18pt; }
li { margin: 2pt 0; }
.checkbox { font-family: "Segoe UI Symbol", sans-serif; color: #1d4ed8; }
"""


def inline(text: str) -> str:
    """Échappe le HTML puis applique le formatage inline."""
    codes: list[str] = []

    def keep_code(match: re.Match[str]) -> str:
        codes.append(match.group(1))
        return f"\x00{len(codes) - 1}\x00"

    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", keep_code, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    for index, code in enumerate(codes):
        text = text.replace(f"\x00{index}\x00", f"<code>{code}</code>")
    return text


def cells(row: str) -> list[str]:
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|"):
        row = row[:-1]
    return [cell.strip() for cell in row.split("|")]


def is_separator(line: str) -> bool:
    stripped = line.strip()
    return bool(re.fullmatch(r"\|?[\s:\-|]+\|?", stripped)) and "-" in stripped


def convert(markdown: str) -> str:
    lines = markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Bloc de code
        if stripped.startswith("```"):
            language = stripped[3:].strip() or "text"
            i += 1
            block: list[str] = []
            while i < n and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            out.append(
                f'<pre><code class="language-{html.escape(language)}">'
                f"{html.escape(chr(10).join(block))}</code></pre>"
            )
            continue

        # Titres
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            out.append(f"<h{level}>{inline(heading.group(2).strip())}</h{level}>")
            i += 1
            continue

        # Séparateur
        if re.fullmatch(r"-{3,}", stripped):
            out.append("<hr/>")
            i += 1
            continue

        # Tableau
        if stripped.startswith("|") and i + 1 < n and is_separator(lines[i + 1]):
            header = cells(line)
            i += 2
            rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            out.append("<table><thead><tr>")
            out.extend(f"<th>{inline(cell)}</th>" for cell in header)
            out.append("</tr></thead><tbody>")
            for row in rows:
                out.append("<tr>")
                out.extend(f"<td>{inline(cell)}</td>" for cell in row)
                out.append("</tr>")
            out.append("</tbody></table>")
            continue

        # Citation
        if stripped.startswith(">"):
            quote: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            text = " ".join(part for part in quote if part)
            out.append(f"<blockquote><p>{inline(text)}</p></blockquote>")
            continue

        # Listes
        if re.match(r"^\s*[-*]\s+", line) or re.match(r"^\s*\d+\.\s+", line):
            ordered = bool(re.match(r"^\s*\d+\.\s+", line))
            tag = "ol" if ordered else "ul"
            items: list[str] = []
            while i < n:
                bullet = re.match(r"^\s*[-*]\s+(.*)$", lines[i])
                number = re.match(r"^\s*\d+\.\s+(.*)$", lines[i])
                if ordered and number:
                    content = number.group(1)
                elif not ordered and bullet:
                    content = bullet.group(1)
                else:
                    break
                checkbox = re.match(r"^\[([ xX])\]\s+(.*)$", content)
                if checkbox:
                    mark = "☑" if checkbox.group(1).lower() == "x" else "☐"
                    content = f'<span class="checkbox">{mark}</span> {checkbox.group(2)}'
                    items.append(f"<li>{content}</li>")
                else:
                    items.append(f"<li>{inline(content)}</li>")
                i += 1
            out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
            continue

        # Ligne vide
        if not stripped:
            i += 1
            continue

        # Paragraphe
        paragraph: list[str] = []
        while i < n:
            current = lines[i]
            current_stripped = current.strip()
            if not current_stripped:
                break
            if current_stripped.startswith(("```", ">", "|")):
                break
            if re.match(r"^(#{1,6})\s+", current):
                break
            if re.fullmatch(r"-{3,}", current_stripped):
                break
            if re.match(r"^\s*[-*]\s+", current) or re.match(r"^\s*\d+\.\s+", current):
                break
            paragraph.append(current_stripped)
            i += 1
        out.append(f"<p>{inline(' '.join(paragraph))}</p>")

    return "\n".join(out)


def find_chrome() -> str | None:
    candidates = [
        os.getenv("CHROME_PATH"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    for name in ("google-chrome", "chromium", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Markdown → HTML/PDF via Chrome headless")
    parser.add_argument("source", type=Path, help="fichier Markdown d'entrée")
    parser.add_argument("output", type=Path, nargs="?", help="fichier PDF de sortie")
    parser.add_argument("--html", type=Path, help="conserver aussi le HTML généré")
    args = parser.parse_args()

    if not args.source.exists():
        print(f"❌ Source introuvable : {args.source}", file=sys.stderr)
        return 1
    if args.output is None and args.html is None:
        print("❌ Indiquez un PDF de sortie ou --html.", file=sys.stderr)
        return 1

    markdown = args.source.read_text(encoding="utf-8")
    body = convert(markdown)
    document = (
        '<!doctype html><html lang="fr"><head><meta charset="utf-8">'
        f"<title>{html.escape(args.source.stem)}</title>"
        f"<style>{CSS}</style></head><body>{body}</body></html>"
    )

    html_path = args.html
    temporary = False
    if html_path is None:
        handle, name = tempfile.mkstemp(suffix=".html")
        os.close(handle)
        html_path = Path(name)
        temporary = True
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(document, encoding="utf-8")

    if args.output is None:
        print(f"✅ HTML généré : {html_path}")
        return 0

    chrome = find_chrome()
    if chrome is None:
        print("❌ Chrome/Edge introuvable. Définissez CHROME_PATH.", file=sys.stderr)
        return 1

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={output}",
        html_path.resolve().as_uri(),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=180)
    if temporary:
        html_path.unlink(missing_ok=True)

    if result.returncode != 0 or not output.exists():
        print("❌ Échec de la génération PDF.", file=sys.stderr)
        print(result.stderr[-2000:], file=sys.stderr)
        return 1

    size_kb = output.stat().st_size / 1024
    print(f"✅ PDF généré : {output} ({size_kb:.1f} Ko)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
