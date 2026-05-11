# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Single-file Python CLI tool (`script.py`) that performs OCR on PDF documents using a local Ollama vision model and outputs Markdown.

### Activate venv

```bash
source /Users/tabo/Desktop/OCR/venv/bin/activate
```

### CLI Commands

**Single PDF mode** — OCR one file and write `.md` alongside it:

```bash
python script.py [pdf_file] [model]          # positional args
python script.py 1.pdf                        # default model (glm-ocr)
python script.py 1.pdf my-model               # custom model
python script.py 1.pdf --dpi 300              # lower DPI
python script.py 1.pdf --output result.md     # write to specific path
python script.py 1.pdf --language japanese
python script.py 1.pdf --timeout 300
python script.py 1.pdf --keep-page-headers
```

**Batch mode** — process all PDFs in a directory tree:

```bash
python script.py --batch /path/to/directory
python script.py --batch /Users/tabo/Zotero/storage
python script.py --batch /Users/tabo/Zotero/storage --force   # overwrite existing .md
```

**Shared options** (work with both modes):

| Flag | Default | Description |
|---|---|---|
| `--ollama-url` | `http://localhost:11434/api/chat` | Ollama API endpoint |
| `--dpi` | `600` | PDF render DPI |
| `--language` | `None` | Document language hint |
| `--timeout` | `180` | Ollama request timeout (seconds) |
| `--keep-page-headers` | `False` | Preserve headers/footers in OCR |
| `-o, --output` | auto (`<pdf>.md`) | Output Markdown path |

**Help:**

```bash
python script.py --help
```

### Dependencies

Runtime: `pymupdf`, `requests`, `urllib3`. Installed in `venv/` (Python 3.9).

## Changes

- Edit `script.py` only. No tests, lint config, or build system exist.
- Follow PEP 8 with type annotations. Use `black` for formatting and `ruff` for linting.
