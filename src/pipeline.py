"""
End-to-end pipeline for latam-admin-parser.

This module owns LLM routing only: it wires the extraction layer
(src/extractor.py) to the prompt layer (src/prompt_engineering.py), calls
Claude, validates the result, and writes JSON to data/processed/.

Run it directly:

    python src/pipeline.py                       # process every PDF in data/raw/
    python src/pipeline.py data/raw/memo.pdf     # process a single document

Without an ANTHROPIC_API_KEY the pipeline falls back to a deterministic mock
so the demo can be exercised offline. The mock never fabricates content: it
returns empty fields and flags itself in the output metadata.
"""

import argparse
import json
import os
import sys

from dotenv import load_dotenv

from extractor import clean_text, extract_pdf_text
from prompt_engineering import OUTPUT_JSON_SCHEMA, SYSTEM_PROMPT, build_user_message

# Claude Opus 4.8 is the default. Override with MODEL=claude-haiku-4-5 for a
# cheaper, faster run when structuring simple one-page memos.
DEFAULT_MODEL = "claude-opus-4-8"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")

EMPTY_RESULT = {
    "document_type": "",
    "date": "",
    "authorities": [],
    "subject": "",
    "main_resolutions": [],
}


def structure_with_claude(text, client, model):
    """
    Send cleaned document text to Claude and return the structured object.

    The response format is constrained by OUTPUT_JSON_SCHEMA, so the API
    guarantees a JSON object matching the schema rather than relying on the
    model to follow formatting instructions.
    """
    import anthropic

    try:
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            output_config={
                "format": {"type": "json_schema", "schema": OUTPUT_JSON_SCHEMA}
            },
            messages=[{"role": "user", "content": build_user_message(text)}],
        )
    except anthropic.NotFoundError:
        raise RuntimeError(f"Unknown model id: {model}")
    except anthropic.AuthenticationError:
        raise RuntimeError("Invalid ANTHROPIC_API_KEY.")
    except anthropic.RateLimitError as e:
        retry_after = e.response.headers.get("retry-after", "60")
        raise RuntimeError(f"Rate limited; retry in {retry_after}s.")
    except anthropic.APIStatusError as e:
        raise RuntimeError(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        raise RuntimeError("Network error reaching the Claude API.")

    if response.stop_reason == "refusal":
        raise RuntimeError("The model declined to process this document.")

    if response.stop_reason == "max_tokens":
        raise RuntimeError("Response truncated; raise max_tokens and retry.")

    payload = next(b.text for b in response.content if b.type == "text")
    return json.loads(payload)


def structure_with_mock(text):
    """
    Offline stand-in for the Claude call, used when no API key is configured.

    This is a deliberately naive anchor-matching pass over the formulaic
    headers of a Spanish memorando. It exists so the pipeline can be run and
    demonstrated without credentials — it does not generalize to resolutions,
    compliance matrices, or any document whose structure it cannot see. Fields
    it cannot find stay empty; it never guesses.
    """
    result = dict(EMPTY_RESULT)
    result["authorities"] = []
    result["main_resolutions"] = []

    anchors = {
        "PARA": None,
        "DE": None,
        "ASUNTO": None,
        "FECHA": None,
    }
    for line in text.splitlines():
        for key in anchors:
            prefix = f"{key}:"
            if line.strip().upper().startswith(prefix):
                anchors[key] = line.strip()[len(prefix):].strip()

    first_line = text.strip().splitlines()[0] if text.strip() else ""
    if first_line:
        result["document_type"] = first_line.split()[0].lower()

    result["date"] = anchors["FECHA"] or ""
    result["subject"] = anchors["ASUNTO"] or ""
    result["authorities"] = [v for v in (anchors["DE"], anchors["PARA"]) if v]

    return result


def get_client():
    """
    Build an Anthropic client, or return None if no credentials are present.
    """
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None

    import anthropic

    return anthropic.Anthropic()


def process_document(pdf_path, client, model):
    """
    Extract, clean, and structure a single PDF. Returns the output record.
    """
    raw = extract_pdf_text(pdf_path)
    if raw.startswith("Error processing document:"):
        raise RuntimeError(raw)

    cleaned = clean_text(raw)
    if not cleaned:
        raise RuntimeError("No text extracted; the PDF may be a scanned image.")

    if client is None:
        structured = structure_with_mock(cleaned)
        engine = "mock"
    else:
        structured = structure_with_claude(cleaned, client, model)
        engine = model

    return {
        "source_file": os.path.basename(pdf_path),
        "engine": engine,
        "characters_extracted": len(cleaned),
        "data": structured,
    }


def write_result(record):
    """
    Write one record to data/processed/<source>.json and return the path.
    """
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    stem = os.path.splitext(record["source_file"])[0]
    out_path = os.path.join(PROCESSED_DIR, f"{stem}.json")

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)

    return out_path


def collect_inputs(argv_paths):
    """
    Resolve the documents to process: explicit paths, or every PDF in data/raw/.
    """
    if argv_paths:
        return argv_paths

    if not os.path.isdir(RAW_DIR):
        return []

    return [
        os.path.join(RAW_DIR, name)
        for name in sorted(os.listdir(RAW_DIR))
        if name.lower().endswith(".pdf")
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("paths", nargs="*", help="PDF files to process")
    args = parser.parse_args()

    load_dotenv()
    model = os.environ.get("MODEL", DEFAULT_MODEL)
    client = get_client()

    if client is None:
        print("No ANTHROPIC_API_KEY found — running in mock mode.\n")

    documents = collect_inputs(args.paths)
    if not documents:
        print(f"No PDFs found. Place one in {RAW_DIR}")
        return 1

    failures = 0
    for pdf_path in documents:
        name = os.path.basename(pdf_path)
        try:
            record = process_document(pdf_path, client, model)
        except Exception as e:
            failures += 1
            print(f"[FAIL] {name}: {e}")
            continue

        out_path = write_result(record)
        print(f"[ OK ] {name} -> {os.path.relpath(out_path, BASE_DIR)}")

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
