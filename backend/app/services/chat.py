from app.config import get_settings
from app.database import conversations, iso, parse_object_id, utcnow
from app.errors import AppError
from app.rag.answer import REFUSAL, compose_answer, snippet
from app.rag.llm import complete
from app.rag.retrieve import retrieve
from app.rag.rewrite import standalone_question


def list_conversations(user: dict) -> list[dict]:
    rows = conversations().find({"user_id": user["_id"]}).sort("updated_at", -1)
    return [
        {
            "id": str(row["_id"]),
            "title": row.get("title") or "New conversation",
            "updated_at": iso(row.get("updated_at")),
            "message_count": len(row.get("messages", [])),
        }
        for row in rows
    ]


def get_conversation(user: dict, conversation_id: str) -> dict:
    row = _owned_conversation(user, conversation_id)
    return _public_conversation(row)


def ask(user: dict, question: str, conversation_id: str | None, document_ids: list[str] | None) -> dict:
    if conversation_id:
        row = _owned_conversation(user, conversation_id)
    else:
        now = utcnow()
        row = {
            "user_id": user["_id"],
            "title": question.strip()[:80],
            "created_at": now,
            "updated_at": now,
            "messages": [],
        }
        inserted = conversations().insert_one(row)
        row["_id"] = inserted.inserted_id
    prior_questions = [message["content"] for message in row["messages"] if message["role"] == "user"]
    search_question = standalone_question(question, prior_questions)
    if get_settings().llm_provider != "extractive" and prior_questions:
        try:
            rewritten = complete(
                "Rewrite the latest counsellor question as one standalone question. Return only that question.",
                "Previous questions:\n"
                + "\n".join(f"- {item}" for item in prior_questions[-4:])
                + f"\n\nLatest question:\n{question}",
            ).strip().strip('"')
            if rewritten:
                search_question = rewritten
        except Exception:
            pass
    found = retrieve(search_question, document_ids)
    answer, used, refused = compose_answer(question, row["messages"], found)
    if refused:
        answer = REFUSAL
        used = []
    now = utcnow()
    sources = [_public_source(chunk) for chunk in used]
    messages = [
        {"role": "user", "content": question.strip(), "created_at": now, "sources": []},
        {
            "role": "assistant",
            "content": answer,
            "created_at": now,
            "refused": refused,
            "sources": sources,
        },
    ]
    conversations().update_one(
        {"_id": row["_id"]},
        {"$push": {"messages": {"$each": messages}}, "$set": {"updated_at": now}},
    )
    return {
        "answer": answer,
        "refused": refused,
        "conversation_id": str(row["_id"]),
        "sources": sources,
    }


def _owned_conversation(user: dict, conversation_id: str) -> dict:
    object_id = parse_object_id(conversation_id, "Conversation")
    row = conversations().find_one({"_id": object_id, "user_id": user["_id"]})
    if row is None:
        raise AppError(404, "not_found", "Conversation not found")
    return row


def _public_source(chunk: dict) -> dict:
    shown = chunk.get("used_text") or chunk["text"]
    return {
        "chunk_id": chunk["chunk_id"],
        "document_id": chunk["document_id"],
        "document": chunk["document"],
        "page": chunk["page"],
        "snippet": snippet(shown),
        "passage": shown,
        "score": round(float(chunk["score"]), 3),
    }


def _public_conversation(row: dict) -> dict:
    messages = []
    for message in row.get("messages", []):
        messages.append(
            {
                "role": message["role"],
                "content": message["content"],
                "created_at": iso(message.get("created_at")),
                "refused": message.get("refused", False),
                "sources": message.get("sources", []),
            }
        )
    return {
        "id": str(row["_id"]),
        "title": row.get("title") or "New conversation",
        "created_at": iso(row.get("created_at")),
        "updated_at": iso(row.get("updated_at")),
        "messages": messages,
    }
