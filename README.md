# PDF2Markdown OCR

A Python CLI tool that performs OCR on PDF documents using a local Ollama vision model and outputs clean Markdown.

Extract readable text from scanned PDFs, images within documents, and complex layouts — preserving headings, paragraphs, lists, tables, equations, references, footnotes, and figure captions.

## Installation

### Prerequisites

- [Python 3.9+](https://www.python.org/downloads/)
- [Ollama](https://ollama.com) running locally (default `http://localhost:11434`)
- A vision model pulled in Ollama (e.g., `glm-ocr`, `llava`, `nanoml-ocr`)

### Setup

```bash
# Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate   # On macOS/Linux
# venv\Scripts\activate    # On Windows

# Install dependencies
pip install pymupdf requests urllib3
```

## Quick Start

OCR a single PDF and save the result:

```bash
python script.py document.pdf
# Output: extracted_pdfs/document.md
```

Process an entire directory of PDFs:

```bash
python script.py --batch ~/Zotero/storage --output-dir ~/ocr-output
```

## CLI Reference

### Single PDF Mode

```
python script.py [pdf_file] [model]
```

| Argument | Default | Description |
|---|---|---|
| `pdf_file` | `1.pdf` | Path to the PDF file |
| `model` | `glm-ocr` | Ollama vision model to use |

### Batch Mode

```
python script.py --batch DIR
```

| Flag | Default | Description |
|------|---------|-------------|
| `--ollama-url` | `http://localhost:11434/api/chat` | Ollama API endpoint |
| `-o, --output` | auto (`<title>.md`) | Output Markdown file path |
| `--output-dir` | `extracted_pdfs` | Output directory for batch mode |
| `--dpi` | `600` | PDF render DPI (higher = more detail, slower) |
| `--language` | `None` | Document language hint (e.g., `japanese`, `chinese`) |
| `--timeout` | `180` | Ollama request timeout in seconds |
| `--keep-page-headers` | `off` | Preserve page headers and footers in output |
| `--batch` | _(none)* | Process all PDFs in a directory tree |
| `--force` | `off` | Overwrite existing `.md` files in batch mode |

*\`--batch\` and single-mode are mutually exclusive — use one or the other.*

## Examples

### Single PDF Mode

**Default settings** — uses `glm-ocr` model, outputs to `extracted_pdfs/`:

```bash
python script.py paper.pdf
```

**Custom model and lower DPI** — faster processing with `nanoml-ocr`:

```bash
python script.py paper.pdf nanoml-ocr --dpi 300
```

**Language hint** — helps the vision model recognize the script:

```bash
python script.py japanese-book.pdf --language japanese
```

**Custom output path** — write to a specific file:

```bash
python script.py paper.pdf --output result.md
```

**Extended timeout** — for large or slow models (5 minutes):

```bash
python script.py thesis.pdf --timeout 300
```

**Preserve page headers** — keep running headers and footers:

```bash
python script.py --keep-page-headers
```

### Batch Mode

**Process all PDFs in a directory tree:**

```bash
python script.py --batch ~/Zotero/storage
```

**Specify a custom output directory:**

```bash
python script.py --batch ~/Zotero/storage --output-dir ~/ocr-output
```

**Force overwrite of existing `.md` files:**

```bash
python script.py --batch ~/Zotero/storage --force
```

**Custom model with batch processing:**

```bash
python script.py --batch ~/Zotero/storage llava --dpi 300 --output-dir ~/ocr-output
```

### Custom Ollama Server

OCR using a remote Ollama instance:

```bash
python script.py paper.pdf --ollama-url http://192.168.1.100:11434/api/chat
```

### Combining Multiple Flags

```bash
python script.py 1.pdf glm-ocr \
  --ollama-url http://localhost:11434/api/chat \
  --dpi 600 \
  --language japanese \
  --timeout 300 \
  --output result.md
```

```bash
python script.py --batch ~/Zotero/storage \
  --force \
  --dpi 300 \
  --output-dir ~/ocr-output \
  --language chinese
```

```
+--------+     +--------+     +----------+     +----------+
|  PDF    |----->| Render |----->| Ollama |----->| Markdown |
|  File   |     | (PDF)  |     | Vision |     |  Output  |
+--------+     +--------+     +----------+     +----------+
                  |               |
                  | Renders to    | Sends base64
                  | PNG images    | image + prompt
                  | at DPI        |
```

1. **PDF Rendering** — PyMuPDF renders each page to a PNG image at the specified DPI
2. **Vision OCR** — Each page image is sent to the Ollama vision model via its `/api/chat` endpoint
3. **Markdown Assembly** — Page outputs are joined with page markers and written as a single `.md` file

### Configuration

**`OLLAMA_URL`** — Change the API endpoint for remote Ollama servers or custom ports:

```bash
--ollama-url http://remote-host:11434/api/chat
```

**Model Selection** — pull your preferred model first:

```bash
ollama pull glm-ocr   # Default, good for multilingual docs
ollama pull llava     # Strong vision model
ollama pull nanoml-ocr # Lightweight alternative
```

**DPI** — controls image resolution. Higher DPI = better OCR quality but slower processing:

| DPI    | Use Case                  |
|--------|---------------------------|
| `150` | Quick previews, text-heavy PDFs |
| `300` | Balanced quality/speed |
| `600` | Default — good for most documents |
| `900+` | Dense layouts, small fonts, tables |

**Timeout** — increase for large PDFs or slower models:

```bash
--timeout 300   # 5 minutes per page
```

## Output Format

Each page of the PDF is rendered as Markdown, separated by page markers:

```markdown
<!-- page 1 -->

# Chapter 1
## Introduction

This is the first paragraph of the document...

## Methods

- Method A
- Method B

| Column 1 | Column 2 |
|----------|----------|
| Value A  | Value B  |

<!-- page 2 -->

...
```

- Headings, paragraphs, lists, and tables are preserved as Markdown equivalents
- Equations are extracted as plain text (LaTeX when recognized)
- References, footnotes, and figure captions are included
- Repetitive page numbers and headers are omitted by default (use `--keep-page-headers` to preserve them)
- Unreadable content is marked with `[unreadable]`

## Troubleshooting

### Connection Errors

```
Ollama request failed: HTTPConnectionPool ...
```

- Ensure Ollama is running: `ollama serve`
- Check the URL: `--ollama-url http://localhost:11434/api/chat`
- Test the connection: `curl http://localhost:11434/api/tags`

### Model Not Found

```
error: model 'glm-ocr' not found
```

Pull the model first:

```bash
ollama pull glm-ocr
```

### Slow Processing

- Reduce DPI: `--dpi 300`
- Use a lighter model: `nanoml-ocr` or `llava`
- Increase timeout to avoid premature cutoff: `--timeout 300`

### Garbled Output

- Provide a language hint: `--language chinese`
- Increase DPI for better image quality: `--dpi 600`
- Try a different model (e.g., `llava` for complex layouts)

### Permission Denied on venv

```bash
source venv/bin/activate   # macOS/Linux
venv\Scripts\activate      # Windows
```

## License

MIT License — see [LICENSE](LICENSE) for details.

## Acknowledgments

- [PyMuPDF](https://pymupdf.readthedocs.io/) — PDF rendering
- [Ollama](https://ollama.com) — Local vision model inference
- Built with [Claude Code](https://claude.ai/code)
