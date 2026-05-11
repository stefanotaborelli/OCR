#!/usr/bin/env python3
import argparse
import base64
import json
import logging
import re
import sys
import tempfile
from pathlib import Path

from typing import Optional
import pymupdf
import requests
import urllib3
for _logger_name in ("urllib3", "urllib3.util", "urllib3.connectionpool"):
    logging.getLogger(_logger_name).setLevel(logging.WARNING)
# ============================================================
# USER CONFIGURATION
# ============================================================
DEFAULT_PDF_FILE = "1.pdf"
DEFAULT_MODEL = "glm-ocr"
DEFAULT_OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_OUTPUT = "extracted_pdfs"
DEFAULT_DPI = 600
DEFAULT_LANGUAGE = None
DEFAULT_TIMEOUT = 180
DEFAULT_KEEP_PAGE_HEADERS = False
# ============================================================


def extract_title(pdf_path: Path) -> str:
    """Extract document title from PDF metadata, falling back to filename stem."""
    try:
        with pymupdf.open(pdf_path) as doc:
            title = doc.metadata.get("title", "")
            if title:
                return title.strip()
    except Exception:
        pass
    return pdf_path.stem


def sanitize_filename(title: str) -> str:
    """Sanitize a title for safe use as a filename."""
    if not title:
        return "document"
    cleaned = re.sub(r"[^\w\s\-]", "", title)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return "document"
    return cleaned[:150]


def find_pdfs(root: Path) -> list[Path]:
    """Recursively find all .pdf files under root, sorted by path."""
    return sorted(root.rglob("*.pdf"))


def sanitize_markdown(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def render_pdf_pages(pdf_path: Path, dpi: int, image_format: str = "png"):
    """Render PDF pages to images and yield (page_number, bytes)."""
    zoom = dpi / 72.0
    matrix = pymupdf.Matrix(zoom, zoom)

    with pymupdf.open(pdf_path) as doc:
        with tempfile.TemporaryDirectory(prefix="pdf_ocr_") as tmpdir:
            tmpdir_path = Path(tmpdir)

            for page_index in range(doc.page_count):
                page = doc[page_index]
                pix = page.get_pixmap(matrix=matrix, alpha=False)

                image_path = tmpdir_path / f"page_{page_index + 1}.{image_format}"
                pix.save(str(image_path))

                yield page_index + 1, image_path.read_bytes()


def call_ollama(api_url: str, model: str, image_bytes: bytes, prompt: str, timeout: int):
    """Send image to Ollama vision model."""
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": prompt,
                "images": [image_b64],
            }
        ],
        "stream": False,
    }

    response = requests.post(api_url, json=payload, timeout=(30, timeout))
    response.raise_for_status()
    data = response.json()

    # Robust parsing
    return data.get("message", {}).get("content") or data.get("response", "")


def build_ocr_prompt(language: Optional[str], keep_page_headers: bool) -> str:
    base = (
        "Perform OCR on this scientific paper page and extract all readable text into Markdown. "
        "Preserve headings, paragraphs, lists, tables, equations, references, footnotes, figure captions, and page ordering as faithfully as possible. "
        "Do not summarize. Do not explain. Return only the extracted Markdown for this page. "
        "If some content is unreadable, keep the surrounding structure and use [unreadable] only where necessary."
    )

    if language:
        base += f" The document language is likely {language}."

    if keep_page_headers:
        base += " Keep page headers and footers if they contain meaningful text."
    else:
        base += " Omit repetitive page headers and page numbers when they do not add meaning."

    return base


def _resolve_output(base: Path, safe_name: str) -> Path:
    """Return (base / safe_name).md, appending _1, _2, etc. on collision."""
    candidate = base / f"{safe_name}.md"
    if not candidate.exists():
        return candidate
    counter = 1
    while True:
        candidate = base / f"{safe_name}_{counter}.md"
        if not candidate.exists():
            return candidate
        counter += 1


def process_batch(
    input_dir: Path,
    output_dir: Path,
    force: bool,
    ollama_url: str,
    model: str,
    dpi: int,
    timeout: int,
    language: Optional[str],
    keep_page_headers: bool,
) -> None:
    """Process all PDFs in a directory tree with OCR, writing .md to output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    pdfs = find_pdfs(input_dir)
    if not pdfs:
        print(f"No PDFs found in {input_dir}", file=sys.stderr)
        return

    prompt = build_ocr_prompt(language, keep_page_headers)
    processed = 0
    skipped = 0
    failed = 0

    for pdf_path in pdfs:
        title = extract_title(pdf_path)
        safe_name = sanitize_filename(title)
        output_path = _resolve_output(output_dir, safe_name)

        if output_path.exists() and not force:
            print(f"Skipped (exists): {pdf_path}", file=sys.stderr)
            skipped += 1
            continue

        try:
            parts: list[str] = []
            for page_number, image_bytes in render_pdf_pages(pdf_path, dpi):
                page_md = call_ollama(
                    ollama_url, model, image_bytes, prompt, timeout,
                )
                page_md = sanitize_markdown(page_md)
                parts.append(f"<!-- page {page_number} -->\n\n{page_md}")
                print(f"  [{pdf_path.name}] page {page_number}", file=sys.stderr)

            final_md = "\n\n".join(parts).strip() + "\n"
            output_path.write_text(final_md, encoding="utf-8")
            print(f"  [{pdf_path.name}] -> {output_path}", file=sys.stderr)
            processed += 1

        except Exception as exc:
            print(f"  [{pdf_path.name}] FAILED: {exc}", file=sys.stderr)
            failed += 1
            continue

    print(
        f"Batch complete: {processed} processed, {skipped} skipped, {failed} failed",
        file=sys.stderr,
    )


def main():
    parser = argparse.ArgumentParser(
        description="OCR a PDF with a local Ollama vision model and save as Markdown.",
    )

    parser.add_argument("pdf_file", nargs="?", default=DEFAULT_PDF_FILE)
    parser.add_argument("model", nargs="?", default=DEFAULT_MODEL)

    parser.add_argument(
        "--ollama-url",
        default=DEFAULT_OLLAMA_URL,
        help=f"default: {DEFAULT_OLLAMA_URL}   example: --ollama-url http://localhost:8080/api/chat",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="",
        help=f"default: <auto>   example: --output result.md",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_OUTPUT,
        help=f"default: {DEFAULT_OUTPUT}   example: --output-dir /tmp/ocr_output",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=DEFAULT_DPI,
        help=f"default: {DEFAULT_DPI}   example: --dpi 300",
    )
    parser.add_argument(
        "--language",
        default=DEFAULT_LANGUAGE,
        help=f"default: None   example: --language japanese",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"default: {DEFAULT_TIMEOUT}   example: --timeout 300",
    )
    parser.add_argument(
        "--keep-page-headers",
        action="store_true",
        default=DEFAULT_KEEP_PAGE_HEADERS,
        help=f"example: --keep-page-headers",
    )

    parser.add_argument(
        "--batch",
        metavar="DIR",
        help=f"example: --batch /Users/tabo/Zotero/storage",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help=f"example: --force (overwrite existing files)",
    )

    args = parser.parse_args()

    # Batch mode
    if args.batch:
        input_dir = Path(args.batch).expanduser().resolve()
        if not input_dir.is_dir():
            print(f"Error: Directory not found: {input_dir}", file=sys.stderr)
            sys.exit(1)
        output_dir = Path(args.output_dir).expanduser().resolve()
        process_batch(
            input_dir=input_dir,
            output_dir=output_dir,
            force=args.force,
            ollama_url=args.ollama_url,
            model=args.model,
            dpi=args.dpi,
            timeout=args.timeout,
            language=args.language,
            keep_page_headers=args.keep_page_headers,
        )
        return

    # Single PDF mode
    pdf_path = Path(args.pdf_file).expanduser().resolve()
    if not pdf_path.exists():
        print(f"Error: PDF not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    output_path = (
        Path(args.output).expanduser().resolve()
        if args.output
        else Path(args.output_dir).expanduser().resolve() / f"{sanitize_filename(extract_title(pdf_path))}.md"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    prompt = build_ocr_prompt(args.language, args.keep_page_headers)
    parts = []

    try:
        for page_number, image_bytes in render_pdf_pages(pdf_path, args.dpi):
            page_md = call_ollama(
                args.ollama_url,
                args.model,
                image_bytes,
                prompt,
                args.timeout,
            )

            page_md = sanitize_markdown(page_md)
            parts.append(f"<!-- page {page_number} -->\n\n{page_md}")

            print(f"Processed page {page_number}", file=sys.stderr)

    except requests.RequestException as exc:
        print(f"Ollama request failed: {exc}", file=sys.stderr)
        sys.exit(2)

    except Exception as exc:
        print(f"Processing failed: {exc}", file=sys.stderr)
        sys.exit(3)

    final_md = "\n\n".join(parts).strip() + "\n"
    output_path.write_text(final_md, encoding="utf-8")

    print(str(output_path))


if __name__ == "__main__":
    main()