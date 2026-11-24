import logging
from pathlib import Path

from bson import ObjectId

from app.config import get_settings
from app.database import chunks, documents, iso, parse_object_id, utcnow
from app.errors import AppError
from app.rag.chunking import chunk_pages
from app.rag.embeddings import embed_texts
from app.rag.extract import extract_pages

logger = logging.getLogger(__name__)
ALLOWED_SUFFIXES = {".pdf", ".md", ".markdown"}
MAX_BYTES = 15 * 1024 * 1024


def list_documents() -> list[dict]:
    rows = documents().find().sort("created_at", -1)
    return [_public_document(row) for row in rows]


def save_upload(filename: str, payload: bytes, user: dict) -> dict:
    filename = Path(filename or "document").name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise AppError(400, "unsupported_file", "Upload a PDF or Markdown file")
    if not payload:
        raise AppError(400, "empty_file", "The file is empty")
    if len(payload) > MAX_BYTES:
        raise AppError(400, "file_too_large", "Files must be 15 MB or smaller")
    now = utcnow()
    document_id = ObjectId()
    stored_name = f"{document_id}{suffix}"
    path = get_settings().storage_path / stored_name
    path.write_bytes(payload)
    record = {
        "_id": document_id,
        "filename": filename,
        "stored_name": stored_name,
        "status": "pending",
        "error": None,
        "page_count": None,
        "chunk_count": 0,
        "uploaded_by": user["_id"],
        "created_at": now,
        "updated_at": now,
    }
    documents().insert_one(record)
    return _public_document(record)


def process_document(document_id: str) -> None:
    document = documents().find_one({"_id": parse_object_id(document_id, "Document")})
    if document is None:
        return
    documents().update_one(
        {"_id": document["_id"]},
        {"$set": {"status": "processing", "error": None, "updated_at": utcnow()}},
    )
    path = get_settings().storage_path / document["stored_name"]
    try:
        pages = extract_pages(path)
        pieces = chunk_pages(pages)
        if not pieces:
            raise ValueError("No text could be chunked from this file")
        vectors = embed_texts([piece["text"] for piece in pieces])
        chunks().delete_many({"document_id": document["_id"]})
        chunk_records = []
        for piece, vector in zip(pieces, vectors):
            chunk_records.append(
                {
                    "document_id": document["_id"],
                    "document_name": document["filename"],
                    "page": piece["page"],
                    "section": piece["section"],
                    "chunk_index": piece["chunk_index"],
                    "text": piece["text"],
                    "embedding": vector,
                }
            )
        chunks().insert_many(chunk_records)
        documents().update_one(
            {"_id": document["_id"]},
            {
                "$set": {
                    "status": "ready",
                    "error": None,
                    "page_count": pages[-1]["page"] if pages else 0,
                    "chunk_count": len(chunk_records),
                    "updated_at": utcnow(),
                }
            },
        )
    except Exception as exc:
        logger.exception("Document processing failed for %s", document_id)
        chunks().delete_many({"document_id": document["_id"]})
        documents().update_one(
            {"_id": document["_id"]},
            {
                "$set": {
                    "status": "failed",
                    "error": str(exc)[:500],
                    "page_count": None,
                    "chunk_count": 0,
                    "updated_at": utcnow(),
                }
            },
        )


def delete_document(document_id: str) -> None:
    object_id = parse_object_id(document_id, "Document")
    document = documents().find_one({"_id": object_id})
    if document is None:
        raise AppError(404, "not_found", "Document not found")
    chunks().delete_many({"document_id": object_id})
    documents().delete_one({"_id": object_id})
    path = get_settings().storage_path / document.get("stored_name", "")
    if path.exists():
        path.unlink()


def _public_document(document: dict) -> dict:
    return {
        "id": str(document["_id"]),
        "filename": document["filename"],
        "status": document["status"],
        "error": document.get("error"),
        "page_count": document.get("page_count"),
        "chunk_count": document.get("chunk_count", 0),
        "created_at": iso(document.get("created_at")),
        "updated_at": iso(document.get("updated_at")),
    }
