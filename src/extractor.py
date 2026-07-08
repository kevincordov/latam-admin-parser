"""
PDF extraction layer for latam-admin-parser.

This module is responsible ONLY for turning a raw PDF into clean text.
It performs no LLM routing (see src/pipeline.py) and holds no prompts
(see src/prompt_engineering.py). Keeping extraction isolated lets us swap
the parsing backend without touching the structuring logic.

Latin American administrative documents (memos, resolutions, compliance
matrices) frequently rely on tables, ruled forms and stamped headers.
pdfplumber preserves that physical layout far better than a plain text
extractor, so it is used as the primary backend with PyPDF2 as a fallback.
"""

import os
import re

import pdfplumber


def _table_to_text(table):
    """
    Flatten a pdfplumber table (list of rows) into pipe-delimited lines.

    Government forms and compliance matrices lose all meaning when their
    columns collapse into a single stream of words. Rendering each row as
    "cell | cell | cell" keeps the tabular relationship readable for both
    humans and the downstream LLM.
    """
    lines = []
    for row in table:
        cells = [(cell or "").strip().replace("\n", " ") for cell in row]
        if any(cells):
            lines.append(" | ".join(cells))
    return "\n".join(lines)


def extract_pdf_text(file_path):
    """
    Extract text and tables from an administrative PDF using pdfplumber.

    For every page we emit the flowing text first, followed by any detected
    tables rendered as pipe-delimited rows. This layout-aware output is what
    makes complex LatAm institutional documents machine-readable.

    Returns the extracted text, or an error string prefixed with "Error"
    so callers can detect failures without raising.
    """
    try:
        chunks = []
        with pdfplumber.open(file_path) as pdf:
            for page_number, page in enumerate(pdf.pages, start=1):
                page_text = page.extract_text() or ""
                if page_text.strip():
                    chunks.append(page_text)

                for table in page.extract_tables():
                    rendered = _table_to_text(table)
                    if rendered:
                        chunks.append(f"[TABLE p.{page_number}]\n{rendered}")

        return "\n\n".join(chunks).strip()
    except Exception as e:
        return f"Error processing document: {e}"


def clean_text(raw_text):
    """
    Normalize extracted text before it is handed to the LLM.

    Administrative PDFs are noisy: repeated blank lines, trailing spaces and
    page-number artifacts add tokens without adding meaning. This keeps the
    document structure intact while trimming that noise.
    """
    # Collapse runs of blank lines into a single blank line.
    text = re.sub(r"\n\s*\n+", "\n\n", raw_text)
    # Strip trailing whitespace on each line.
    text = "\n".join(line.rstrip() for line in text.splitlines())
    # Drop isolated page-number lines (e.g. "3" or "- 3 -").
    text = re.sub(r"(?m)^\s*-?\s*\d{1,3}\s*-?\s*$", "", text)
    return text.strip()


if __name__ == "__main__":
    # Resolve the sample path relative to this file so the script runs
    # from any working directory.
    base_dir = os.path.dirname(os.path.abspath(__file__))
    test_file = os.path.join(base_dir, "..", "data", "raw", "memorando_ejemplo.pdf")

    if os.path.exists(test_file):
        raw = extract_pdf_text(test_file)
        cleaned = clean_text(raw)
        print("--- Cleaned text ready for structuring ---")
        preview = cleaned[:500]
        print(preview + ("...\n[Continues]" if len(cleaned) > 500 else ""))
    else:
        print(f"Please place a test file at: {test_file}")
