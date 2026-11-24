from fpdf import FPDF
from bson import ObjectId

from app.database import chunks
from tests.conftest import create_user, login


def test_another_counsellor_cannot_read_a_conversation(client):
    create_user("Sara Rahman", "sara.rahman@example.com", "Counsellor123!", "counsellor")
    create_user("Omar Haddad", "omar.haddad@example.com", "Counsellor123!", "counsellor")
    sara = login(client, "sara.rahman@example.com", "Counsellor123!")
    asked = client.post(
        "/chat/ask",
        headers={"Authorization": f"Bearer {sara}"},
        json={"question": "Where is the admissions office?"},
    )
    assert asked.status_code == 200, asked.text
    conversation_id = asked.json()["conversation_id"]

    omar = login(client, "omar.haddad@example.com", "Counsellor123!")
    denied = client.get(
        f"/conversations/{conversation_id}",
        headers={"Authorization": f"Bearer {omar}"},
    )
    assert denied.status_code == 404
    error = denied.json()["error"]
    assert error["code"] == "not_found"
    assert error["message"] == "Conversation not found"
    assert "messages" not in denied.json()
    assert "sources" not in denied.json()
    assert "answer" not in denied.json()

    visible = client.get("/conversations", headers={"Authorization": f"Bearer {omar}"})
    assert visible.status_code == 200
    assert all(item["id"] != conversation_id for item in visible.json())

    owner = client.get(
        f"/conversations/{conversation_id}",
        headers={"Authorization": f"Bearer {sara}"},
    )
    assert owner.status_code == 200
    assert owner.json()["messages"]
    assert owner.json()["messages"][0]["content"] == "Where is the admissions office?"


def test_unreadable_pdf_fails_without_leaving_chunks(client):
    create_user("Admin User", "admin@example.com", "Admin123!", "admin")
    token = login(client, "admin@example.com", "Admin123!")
    headers = {"Authorization": f"Bearer {token}"}
    pdf = FPDF()
    pdf.add_page()
    upload = client.post(
        "/documents",
        headers=headers,
        files={"file": ("blank.pdf", bytes(pdf.output()), "application/pdf")},
    )
    assert upload.status_code == 202, upload.text
    document_id = upload.json()["id"]

    listed = client.get("/documents", headers=headers)
    assert listed.status_code == 200
    row = next(item for item in listed.json() if item["id"] == document_id)
    assert row["status"] == "failed"
    assert row["error"]
    assert "No text could be read" in row["error"]
    assert chunks().count_documents({"document_id": ObjectId(document_id)}) == 0
