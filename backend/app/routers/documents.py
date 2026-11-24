from fastapi import APIRouter, BackgroundTasks, Depends, UploadFile

from app.security import get_current_user, require_admin
from app.services.documents import delete_document, list_documents, process_document, save_upload

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("")
def get_documents(_: dict = Depends(get_current_user)) -> list[dict]:
    return list_documents()


@router.post("", status_code=202)
async def upload_document(
    background: BackgroundTasks,
    file: UploadFile,
    user: dict = Depends(require_admin),
) -> dict:
    payload = await file.read()
    record = save_upload(file.filename or "document", payload, user)
    background.add_task(process_document, record["id"])
    return record


@router.delete("/{document_id}")
def remove_document(document_id: str, _: dict = Depends(require_admin)) -> dict:
    delete_document(document_id)
    return {"deleted": True}
