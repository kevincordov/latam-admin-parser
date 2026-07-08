import os
from PyPDF2 import PdfReader


def extract_pdf_text(file_path):
    """
    Extracts raw text from an administrative PDF document.
    """
    try:
        reader = PdfReader(file_path)
        full_text = ""

        for page in reader.pages:
            full_text += (page.extract_text() or "") + "\n"

        return full_text.strip()
    except Exception as e:
        return f"Error processing document: {e}"


def prepare_for_llm(raw_text):
    """
    Prepares extracted text to be sent to the LLM.
    (Claude API integration will be added here).
    """
    # Basic cleaning of line breaks and repetitive headers
    clean_text = raw_text.replace('\n\n', '\n')

    print("--- Text ready for structuring ---")
    print(clean_text[:500] + "...\n[Continues]")
    # TODO: Send 'clean_text' to LLM with system prompt


if __name__ == "__main__":
    # Resolve the test path relative to this file, so the script works
    # no matter which directory you run it from.
    base_dir = os.path.dirname(os.path.abspath(__file__))
    test_file = os.path.join(base_dir, "..", "data", "raw", "memorando_ejemplo.pdf")

    if os.path.exists(test_file):
        text = extract_pdf_text(test_file)
        prepare_for_llm(text)
    else:
        print(f"Please place a test file at: {test_file}")
