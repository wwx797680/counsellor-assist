from pathlib import Path

from pypdf import PdfReader

PAGE_BREAK = "<<<PAGE>>>"


def extract_pages(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _extract_pdf(path)
    if suffix in {".md", ".markdown"}:
        return _extract_markdown(path.read_text(encoding="utf-8"))
    raise ValueError("Only PDF and Markdown files are supported")


def _extract_pdf(path: Path) -> list[dict]:
    reader = PdfReader(str(path))
    pages = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        cleaned = text.strip()
        if cleaned:
            pages.append({"page": index, "text": cleaned})
    if not pages:
        raise ValueError("No text could be read from this PDF. Scanned pages need a text layer.")
    return pages


def _extract_markdown(text: str) -> list[dict]:
    parts = text.split(PAGE_BREAK)
    pages = []
    for index, part in enumerate(parts, start=1):
        cleaned = part.strip()
        if cleaned:
            pages.append({"page": index, "text": cleaned})
    if not pages:
        raise ValueError("The Markdown file is empty")
    return pages
