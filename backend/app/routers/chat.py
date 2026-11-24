from fastapi import APIRouter, Depends

from app.schemas import AskRequest
from app.security import get_current_user
from app.services.chat import ask, get_conversation, list_conversations

router = APIRouter(tags=["chat"])


@router.post("/chat/ask")
def ask_question(payload: AskRequest, user: dict = Depends(get_current_user)) -> dict:
    return ask(user, payload.question, payload.conversation_id, payload.document_ids)


@router.get("/conversations")
def get_conversations(user: dict = Depends(get_current_user)) -> list[dict]:
    return list_conversations(user)


@router.get("/conversations/{conversation_id}")
def read_conversation(conversation_id: str, user: dict = Depends(get_current_user)) -> dict:
    return get_conversation(user, conversation_id)
