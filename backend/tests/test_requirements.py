from datetime import timedelta

from app.database import enquiries, utcnow
from app.rag.chunking import chunk_pages
from app.rag.extract import extract_pages
from app.rag.rewrite import standalone_question
from tests.conftest import create_user, login


def _auth(client, role="counsellor", email="sara.rahman@example.com"):
    name = "Sara Rahman" if role == "counsellor" else "Admin User"
    create_user(name, email, "Counsellor123!", role)
    return login(client, email, "Counsellor123!")


def test_filters_search_and_pagination(client):
    counsellor_id = create_user("Omar Haddad", "omar.haddad@example.com", "Counsellor123!", "counsellor")
    token = _auth(client)
    headers = {"Authorization": f"Bearer {token}"}
    created = []
    for name, email, nationality in [
        ("Aisha Khan", "aisha.khan@example.com", "India"),
        ("Jonah Adeyemi", "jonah.adeyemi@example.com", "Nigeria"),
        ("Lina Haddad", "lina.haddad@example.com", "Jordan"),
    ]:
        response = client.post(
            "/enquiries",
            headers=headers,
            json={
                "student_name": name,
                "email": email,
                "phone": "+971501112233",
                "nationality": nationality,
                "course": "BSc Computer Science",
                "intake": "September 2027",
                "assigned_counsellor_id": counsellor_id,
            },
        )
        assert response.status_code == 201, response.text
        created.append(response.json())
    india = client.get("/enquiries?nationality=India", headers=headers)
    assert india.status_code == 200
    assert india.json()["total"] == 1
    assert india.json()["items"][0]["student_name"] == "Aisha Khan"
    search = client.get("/enquiries?q=jonah.adeyemi", headers=headers)
    assert search.json()["total"] == 1
    page = client.get("/enquiries?page=2&page_size=1", headers=headers)
    body = page.json()
    assert body["page"] == 2
    assert body["page_size"] == 1
    assert body["total"] == 3
    assert len(body["items"]) == 1
    note = client.patch(
        f"/enquiries/{created[0]['id']}",
        headers=headers,
        json={"status": "applied", "note": "Offer discussed with the family."},
    )
    assert note.status_code == 200
    detail = note.json()
    assert detail["status"] == "applied"
    assert detail["notes"][0]["author_name"] == "Sara Rahman"
    assert detail["notes"][0]["created_at"]
    assert [event["status"] for event in detail["status_history"]] == ["new", "applied"]


def test_stats_use_the_applied_timestamp(client):
    counsellor_id = create_user("Omar Haddad", "omar.haddad@example.com", "Counsellor123!", "counsellor")
    token = _auth(client)
    now = utcnow()
    enquiries().insert_one(
        {
            "student_name": "Early Applicant",
            "email": "early@example.com",
            "phone": "+971500000001",
            "nationality": "Kenya",
            "course": "MSc Data Analytics",
            "intake": "September 2027",
            "status": "applied",
            "assigned_counsellor_id": __import__("bson").ObjectId(counsellor_id),
            "assigned_counsellor_name": "Omar Haddad",
            "notes": [],
            "status_history": [
                {"status": "new", "changed_at": now - timedelta(days=10), "changed_by": __import__("bson").ObjectId(counsellor_id)},
                {"status": "applied", "changed_at": now, "changed_by": __import__("bson").ObjectId(counsellor_id)},
            ],
            "created_at": now - timedelta(days=10),
            "updated_at": now,
        }
    )
    enquiries().insert_one(
        {
            "student_name": "Still New",
            "email": "new@example.com",
            "phone": "+971500000002",
            "nationality": "Kenya",
            "course": "MSc Data Analytics",
            "intake": "September 2027",
            "status": "new",
            "assigned_counsellor_id": __import__("bson").ObjectId(counsellor_id),
            "assigned_counsellor_name": "Omar Haddad",
            "notes": [],
            "status_history": [
                {"status": "new", "changed_at": now - timedelta(days=2), "changed_by": __import__("bson").ObjectId(counsellor_id)},
            ],
            "created_at": now - timedelta(days=2),
            "updated_at": now,
        }
    )
    response = client.get("/stats/enquiries", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["average_days_new_to_applied"] == 10.0
    assert body["new_to_applied_sample_size"] == 1
    assert len(body["new_per_week"]) == 8
    status_counts = {item["status"]: item["count"] for item in body["count_by_status"]}
    assert status_counts["applied"] == 1
    assert status_counts["new"] == 1
    assert body["top_courses"][0]["course"] == "MSc Data Analytics"


def test_markdown_pages_and_long_page_chunks(tmp_path):
    path = tmp_path / "guide.md"
    path.write_text("# One\n\nFirst page.\n<<<PAGE>>>\n# Two\n\nSecond page.", encoding="utf-8")
    pages = extract_pages(path)
    assert [page["page"] for page in pages] == [1, 2]
    long_page = {"page": 4, "text": "\n\n".join(f"Paragraph {index} about the visa desk rule." for index in range(80))}
    chunks = chunk_pages([long_page, {"page": 5, "text": "Diploma students use the Cedar Annex tray."}], chunk_tokens=80, overlap_tokens=20)
    assert all(chunk["page"] == 4 for chunk in chunks if "Paragraph" in chunk["text"])
    assert any(chunk["page"] == 5 for chunk in chunks)
    assert len([chunk for chunk in chunks if chunk["page"] == 4]) > 1


def test_pdf_extraction_keeps_page_numbers(tmp_path):
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(0, 8, "Page one says the application fee is AED 350.")
    pdf.add_page()
    pdf.multi_cell(0, 8, "Page two says the medical test happens after landing.")
    path = tmp_path / "policy.pdf"
    path.write_bytes(bytes(pdf.output()))
    pages = extract_pages(path)
    assert pages[0]["page"] == 1
    assert "350" in pages[0]["text"]
    assert pages[1]["page"] == 2
    assert "after landing" in pages[1]["text"]


def test_unknown_topic_is_not_supported_by_a_nearby_page():
    from app.rag.answer import select_supporting_chunks

    chunk = {
        "text": "Gulf Horizon University is in Dubai. The application deadline is 14 March 2027.",
        "score": 0.82,
        "page": 1,
        "document": "guide.md",
        "chunk_id": "1",
        "document_id": "a",
    }
    assert select_supporting_chunks("What is the capital of the UAE?", [chunk]) == []
    supported = select_supporting_chunks("What is the application deadline?", [chunk])
    assert supported and supported[0]["page"] == 1
    withdrawal = {
        **chunk,
        "text": "If the withdrawal arrives 21 or more days before the intake start, GHU refunds 80 percent of the tuition.",
    }
    assert select_supporting_chunks(
        "What tuition refund applies if a student withdraws 21 days before the intake start?",
        [withdrawal],
    )


def test_followup_rewrite_keeps_the_new_topic():
    rewritten = standalone_question(
        "and what about diploma students?",
        ["Which documents do I need for the entry permit?"],
    )
    assert rewritten.startswith("and what about diploma students?")
    assert "entry permit" in rewritten


def test_delete_removes_chunks(client, monkeypatch):
    monkeypatch.setattr("app.services.documents.embed_texts", lambda texts: [[0.1, 0.2, 0.3] for _ in texts])
    create_user("Admin User", "admin@example.com", "Admin123!", "admin")
    from app.database import users
    from app.security import create_token as issue

    admin = users().find_one({"email": "admin@example.com"})
    token = issue(admin)
    headers = {"Authorization": f"Bearer {token}"}
    upload = client.post(
        "/documents",
        headers=headers,
        files={"file": ("notes.md", b"# Visa\n\nThe medical test is after landing.", "text/markdown")},
    )
    assert upload.status_code == 202, upload.text
    document_id = upload.json()["id"]
    from app.database import chunks, documents

    stored = documents().find_one({"filename": "notes.md"})
    assert stored["status"] == "ready"
    assert chunks().count_documents({"document_id": stored["_id"]}) >= 1
    deleted = client.delete(f"/documents/{document_id}", headers=headers)
    assert deleted.status_code == 200
    assert documents().count_documents({"_id": stored["_id"]}) == 0
    assert chunks().count_documents({"document_id": stored["_id"]}) == 0
