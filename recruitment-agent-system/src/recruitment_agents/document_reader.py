from io import BytesIO
from pathlib import Path


def read_document_text(content: bytes, filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in {".txt", ".md", ".csv"}:
        return content.decode("utf-8", errors="ignore").strip()
    if suffix == ".pdf":
        return _read_pdf(content)
    if suffix == ".docx":
        return _read_docx(content)
    raise ValueError(f"Unsupported file type: {suffix or filename}")


def _read_pdf(content: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(content))
    page_text = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(text.strip() for text in page_text if text.strip()).strip()


def _read_docx(content: bytes) -> str:
    from docx import Document

    document = Document(BytesIO(content))
    paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    table_cells: list[str] = []
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                text = cell.text.strip()
                if text:
                    table_cells.append(text)
    return "\n".join(paragraphs + table_cells).strip()
