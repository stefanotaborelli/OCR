"""Tests for batch PDF OCR functionality."""

import pathlib
import tempfile

import pytest
import pymupdf

from script import (
    extract_title,
    find_pdfs,
    sanitize_filename,
    sanitize_markdown,
    build_ocr_prompt,
    _resolve_output,
)


# ── extract_title ─────────────────────────────────────────────────

class TestExtractTitle:
    def test_fallback_to_filename_when_no_title(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            import pymupdf

            doc = pymupdf.open()
            doc.new_page()
            doc.metadata["title"] = ""
            doc.save(tmp.name)
            doc.close()

        result = extract_title(pathlib.Path(tmp.name))
        assert result == pathlib.Path(tmp.name).stem

    def test_fallback_to_filename_when_empty_title(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            import pymupdf

            doc = pymupdf.open()
            doc.new_page()
            doc.metadata["title"] = None
            doc.save(tmp.name)
            doc.close()

        result = extract_title(pathlib.Path(tmp.name))
        assert result == pathlib.Path(tmp.name).stem

    def test_fallback_returns_stem_for_non_existent_path(self):
        path = pathlib.Path("/some/path/my_paper_42.pdf")
        result = extract_title(path)
        assert result == "my_paper_42"


# ── sanitize_filename ────────────────────────────────────────────

class TestSanitizeFilename:
    def test_removes_special_chars(self):
        result = sanitize_filename("Hello: World! <test> *file*")
        assert result == "Hello World test file"

    def test_truncates_long_names(self):
        long_name = "a" * 200
        result = sanitize_filename(long_name)
        assert len(result) <= 150

    def test_strips_whitespace(self):
        result = sanitize_filename("  hello world  ")
        assert result == "hello world"

    def test_handles_empty_string(self):
        result = sanitize_filename("")
        assert result == "document"

    def test_preserves_underscores_and_dashes(self):
        result = sanitize_filename("my_file-name test")
        assert result == "my_file-name test"

    def test_replaces_consecutive_spaces(self):
        result = sanitize_filename("hello   world")
        assert "  " not in result

    def test_normal_text_unchanged(self):
        result = sanitize_filename("Introduction to Machine Learning")
        assert result == "Introduction to Machine Learning"


# ── find_pdfs ───────────────────────────────────────────────────

class TestFindPdfs:
    def test_finds_pdfs_in_subdirectories(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = pathlib.Path(tmpdir)
            (root / "a.pdf").write_text("x")
            sub = root / "sub"
            sub.mkdir()
            (sub / "b.pdf").write_text("x")
            (sub / "c.txt").write_text("x")

            results = find_pdfs(root)
            names = [p.name for p in results]
            assert "a.pdf" in names
            assert "b.pdf" in names
            assert "c.txt" not in names

    def test_returns_sorted_list(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = pathlib.Path(tmpdir)
            (root / "z.pdf").write_text("x")
            (root / "a.pdf").write_text("x")
            (root / "m.pdf").write_text("x")

            results = find_pdfs(root)
            names = [p.name for p in results]
            assert names == ["a.pdf", "m.pdf", "z.pdf"]

    def test_ignores_non_pdf_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = pathlib.Path(tmpdir)
            (root / "x.txt").write_text("x")
            (root / "y.md").write_text("x")

            results = find_pdfs(root)
            assert results == []


# ── sanitize_markdown ────────────────────────────────────────────

class TestSanitizeMarkdown:
    def test_normalizes_crlf(self):
        result = sanitize_markdown("line1\r\nline2\r\n")
        assert "\r" not in result

    def test_collapses_excessive_blank_lines(self):
        result = sanitize_markdown("a\n\n\n\nb")
        assert result == "a\n\nb"

    def test_strips_trailing_whitespace_and_adds_final_newline(self):
        result = sanitize_markdown("  hello  \n  ")
        assert result == "hello\n"

    def test_empty_input(self):
        result = sanitize_markdown("")
        assert result == "\n"


# ── build_ocr_prompt ─────────────────────────────────────────────

class TestBuildOcrPrompt:
    def test_base_without_language_or_headers(self):
        result = build_ocr_prompt(None, False)
        assert "The document language is likely" not in result
        assert "Omit repetitive page headers" in result

    def test_includes_language_hint(self):
        result = build_ocr_prompt("japanese", False)
        assert "The document language is likely japanese" in result

    def test_keeps_page_headers_when_flagged(self):
        result = build_ocr_prompt(None, True)
        assert "Keep page headers and footers" in result
        assert "Omit repetitive page headers" not in result

    def test_omits_headers_by_default(self):
        result = build_ocr_prompt(None, False)
        assert "Omit repetitive page headers" in result


# ── _resolve_output ──────────────────────────────────────────────

class TestResolveOutput:
    def test_returns_candidate_when_no_collision(self, tmp_path: pathlib.Path):
        result = _resolve_output(tmp_path, "doc")
        assert result == tmp_path / "doc.md"

    def test_appends_counter_on_first_collision(self, tmp_path: pathlib.Path):
        (tmp_path / "doc.md").touch()
        result = _resolve_output(tmp_path, "doc")
        assert result == tmp_path / "doc_1.md"

    def test_skips_existing_counters(self, tmp_path: pathlib.Path):
        (tmp_path / "doc.md").touch()
        (tmp_path / "doc_1.md").touch()
        result = _resolve_output(tmp_path, "doc")
        assert result == tmp_path / "doc_2.md"

    def test_different_names_dont_collide(self, tmp_path: pathlib.Path):
        (tmp_path / "other.md").touch()
        result = _resolve_output(tmp_path, "doc")
        assert result == tmp_path / "doc.md"
