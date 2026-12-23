"""Session-local PDF ingestion with page provenance."""
from hashlib import sha256
from io import BytesIO
from pypdf import PdfReader

MAX_BYTES = 25 * 1024 * 1024
MAX_PAGES = 300
MAX_PASSAGES = 300


def ingest(name, data):
    if not name.lower().endswith(".pdf") or not data.startswith(b"%PDF-"):
        raise ValueError("Select a valid PDF file.")
    if len(data) > MAX_BYTES:
        raise ValueError("The PDF exceeds 25 MB.")
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("Upload an unlocked copy of this encrypted PDF.")
        pages = len(reader.pages)
        if not pages:
            raise ValueError("This PDF has no pages.")
        if pages > MAX_PAGES:
            raise ValueError("Split the PDF into files of at most 300 pages.")
        passages = []
        truncated = False
        for page, obj in enumerate(reader.pages, 1):
            words = (obj.extract_text() or "").split()
            for offset in range(0, len(words), 120):
                if len(passages) == MAX_PASSAGES:
                    truncated = True
                    break
                passages.append({"page": page, "text": " ".join(words[offset:offset + 150])})
                if offset + 150 >= len(words):
                    break
            if truncated:
                break
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("The PDF could not be read. Try a fresh copy.") from exc
    if not passages:
        raise ValueError("No searchable text found. Scanned reports need OCR first.")
    return dict(id=sha256(data).hexdigest(), name=name, size=len(data), pages=pages,
                passages=passages, truncated=truncated)
