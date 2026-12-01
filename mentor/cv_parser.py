"""Extract plain text from an uploaded CV (PDF, DOCX or TXT)."""

import io

MAX_CV_CHARS = 6000


class CVParseError(Exception):
    pass


def extract_text(uploaded_file) -> str:
    name = uploaded_file.name.lower()
    data = uploaded_file.getvalue()

    if name.endswith(".pdf"):
        from pypdf import PdfReader

        try:
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception as exc:  # corrupt / encrypted PDFs
            raise CVParseError(f"Couldn't read that PDF ({exc}).") from exc
    elif name.endswith(".docx"):
        from docx import Document

        try:
            doc = Document(io.BytesIO(data))
            text = "\n".join(p.text for p in doc.paragraphs)
        except Exception as exc:
            raise CVParseError(f"Couldn't read that Word file ({exc}).") from exc
    elif name.endswith(".txt"):
        text = data.decode("utf-8", errors="ignore")
    else:
        raise CVParseError("Please upload a PDF, DOCX or TXT file.")

    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if len(text) < 50:
        raise CVParseError(
            "We couldn't find much text in that file. If it's a scanned PDF, "
            "try exporting it as a text-based PDF or DOCX."
        )
    return text[:MAX_CV_CHARS]
