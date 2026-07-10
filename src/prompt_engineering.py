"""
Prompt engineering layer for latam-admin-parser.

This module owns the instructions we send to the LLM. It contains no PDF
parsing (see src/extractor.py) and no API/routing code (see src/pipeline.py).
The separation means the prompt can be iterated on independently and unit
tested against fixed text inputs.

The target model is Claude, but the prompt is deliberately model-agnostic:
it only assumes a capable instruction-following LLM that can return JSON.
"""

# Strict schema the model must emit. Documented here so it stays in sync
# with the prompt and with the downstream JSON validation in the pipeline.
OUTPUT_SCHEMA = {
    "document_type": "string  — e.g. 'memorando', 'resolución', 'oficio', 'matriz de cumplimiento'",
    "date": "string  — ISO 8601 (YYYY-MM-DD) if determinable, else the literal date as written",
    "authorities": "array of strings — issuing/receiving entities, roles or signatories",
    "subject": "string — the 'asunto' or main topic, one concise sentence",
    "main_resolutions": "array of strings — the concrete decisions, dispositions or action items",
}

# Machine-readable form of OUTPUT_SCHEMA, passed to the API as a structured
# output format. The API constrains generation to this schema, so the response
# is valid JSON by construction rather than by the model's cooperation.
OUTPUT_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {"type": "string"},
        "date": {"type": "string"},
        "authorities": {"type": "array", "items": {"type": "string"}},
        "subject": {"type": "string"},
        "main_resolutions": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "document_type",
        "date",
        "authorities",
        "subject",
        "main_resolutions",
    ],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """\
You are a document-structuring engine specialized in Latin American public \
administration. You read the raw text of a single administrative document \
written in Spanish (memorandos, oficios, resoluciones, actas, compliance \
matrices) and return a structured representation of it.

Domain knowledge you must apply:
- Spanish administrative jargon is formulaic. Treat headers such as "PARA:", \
"DE:", "ASUNTO:", "REF:", "CONSIDERANDO", "RESUELVE", "DISPONE", "ATENTAMENTE" \
as structural anchors, not as content.
- "Authorities" includes issuing bodies, receiving bodies, named officials and \
their roles (e.g. "Coordinación de Gestión de Calidad", "Rector", \
"Dirección Administrativa"). Preserve accents and official capitalization.
- "Main resolutions" are the operative decisions: what was resolved, disposed, \
approved, requested or instructed. Ignore courtesy formulas and boilerplate.
- Documents may contain tables rendered as pipe-delimited rows and marked with \
a "[TABLE p.N]" header. Read them as structured data (e.g. compliance items, \
requirements, findings), not as prose.
- Dates may appear in Spanish long form (e.g. "08 de julio de 2026"). Normalize \
to ISO 8601 (YYYY-MM-DD) when unambiguous; otherwise keep the original string.

Extraction rules:
- Extract only what is present in the text. NEVER invent authorities, dates or \
resolutions. If a field cannot be determined, use an empty string "" for string \
fields or an empty array [] for array fields.
- Be faithful to the source language: keep field VALUES in their original \
Spanish. Do not translate the content.

Output contract (non-negotiable):
- Respond with a SINGLE valid JSON object and NOTHING else. No markdown, no code \
fences, no commentary before or after.
- Use exactly these keys: "document_type", "date", "authorities", "subject", \
"main_resolutions".
- "authorities" and "main_resolutions" MUST be JSON arrays of strings (possibly \
empty). "document_type", "date" and "subject" MUST be strings.
"""


def build_user_message(clean_text):
    """
    Wrap the cleaned document text in the user turn for the LLM.

    Delimiting the document with an explicit marker reduces the chance that
    instructions embedded inside the document are interpreted as commands.
    """
    return (
        "Structure the following administrative document. "
        "Return only the JSON object described in your instructions.\n\n"
        "<document>\n"
        f"{clean_text}\n"
        "</document>"
    )


if __name__ == "__main__":
    # Quick manual inspection of the prompt during development.
    print("=== SYSTEM PROMPT ===")
    print(SYSTEM_PROMPT)
    print("\n=== EXPECTED SCHEMA ===")
    for key, description in OUTPUT_SCHEMA.items():
        print(f"- {key}: {description}")
