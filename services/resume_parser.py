"""Extract selectable text from supported resume formats."""
from pathlib import Path

import pymupdf
from docx import Document

ALLOWED_EXTENSIONS = {"pdf", "docx"}
MAX_FILE_SIZE = 5 * 1024 * 1024


class ResumeParseError(ValueError):
    """Raised when a resume cannot safely be read."""


def extract_resume_text(uploaded_file):
    """Read PDF/DOCX content in memory; uploaded resumes are not saved to disk."""
    filename = Path(uploaded_file.filename or "").name
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in ALLOWED_EXTENSIONS:
        raise ResumeParseError("Choose a PDF or DOCX resume.")

    data = uploaded_file.read(MAX_FILE_SIZE + 1)
    if not data:
        raise ResumeParseError("The selected file is empty.")
    if len(data) > MAX_FILE_SIZE:
        raise ResumeParseError("The file is larger than 5 MB. Choose a smaller resume.")

    try:
        if extension == "pdf":
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                text = "\n".join(page.get_text("text") for page in pdf)
        else:
            import io

            document = Document(io.BytesIO(data))
            parts = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                parts.extend(cell.text for row in table.rows for cell in row.cells)
            text = "\n".join(parts)
    except Exception as error:  # Invalid, encrypted, or damaged documents.
        raise ResumeParseError("We could not read that file. Try another PDF or DOCX, or paste the resume text.") from error

    if not text.strip():
        raise ResumeParseError("No selectable text was found. Paste the resume text or use a text-based PDF/DOCX.")
    return text.strip()
