# latam-admin-parser

Extract and structure information from Latin American administrative documents
(memos, compliance matrices, ISO records) using PDF parsing and the Claude API.

## Why

Administrative and quality-management workflows across LATAM organizations still
rely heavily on unstructured PDF documents. This project turns those documents
into clean, structured data ready to be reasoned over by a Large Language Model.

## Pipeline

1. **Extract** — pull raw text from an administrative PDF (`src/extractor.py`).
2. **Clean** — normalize line breaks and repetitive headers.
3. **Structure** — send the cleaned text to Claude with a system prompt to
   produce structured output *(in progress)*.

## Project structure

```
latam-admin-parser/
├── data/
│   ├── raw/          # source PDF documents
│   └── processed/    # structured output
├── src/
│   └── extractor.py  # PDF text extraction (phase 1)
├── requirements.txt
└── README.md
```

## Requirements

- Python 3.10+
- Dependencies listed in `requirements.txt`

```bash
pip install -r requirements.txt
```

## Usage

Place a PDF at `data/raw/memorando_ejemplo.pdf`, then run:

```bash
python src/extractor.py
```

## Roadmap

- [x] PDF text extraction
- [ ] Claude API integration for structured extraction
- [ ] Compliance-matrix schema and validation
- [ ] Batch processing of `data/raw/`

## License

MIT
