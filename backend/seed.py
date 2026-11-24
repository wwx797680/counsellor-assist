"""Reset demo data: two roles, 30 enquiries, and the sample handbooks.

Running this deletes users, documents, chunks, conversations, and enquiries
in the configured database, then builds them again.
"""

from __future__ import annotations

import random
import sys
from datetime import timedelta
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.config import REPO_ROOT, get_settings  # noqa: E402
from app.database import chunks, conversations, documents, enquiries, users, utcnow  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.services.documents import process_document, save_upload  # noqa: E402

FIRST = [
    "Aisha", "Bilal", "Chiamaka", "Divya", "Elias", "Farah", "Hassan", "Imani",
    "Jonah", "Kavya", "Leila", "Mateo", "Nadia", "Omar", "Priya", "Rania",
    "Sami", "Tara", "Usman", "Valeria", "Yasmin", "Zain", "Amira", "David",
    "Noor", "Felix", "Hana", "Ibrahim", "Lina", "Meera",
]
LAST = [
    "Khan", "Mensah", "Sharma", "Haddad", "Okeke", "Rahman", "Santos", "Nair",
    "Diallo", "Farouk", "Pereira", "Qureshi", "Adeyemi", "Costa", "Ibrahim",
    "Joseph", "Malik", "Fernandes", "Saleh", "Kapoor",
]
NATIONALITIES = [
    "India", "Pakistan", "Nigeria", "Egypt", "Philippines", "Jordan",
    "Nepal", "Kenya", "Sri Lanka", "Bangladesh",
]
COURSES = [
    "BSc Computer Science",
    "BA Business Administration",
    "Diploma in Hospitality",
    "MSc Data Analytics",
    "BA Graphic Design",
    "Diploma in Culinary Arts",
]
INTAKES = ["September 2027", "January 2028"]
STATUS_PLAN = (
    ["new"] * 6
    + ["contacted"] * 5
    + ["documents pending"] * 5
    + ["applied"] * 5
    + ["visa in process"] * 5
    + ["closed"] * 4
)
ORDER = ["new", "contacted", "documents pending", "applied", "visa in process", "closed"]
NOTE_LINES = [
    "Asked for the entry permit document list and the medical test timing.",
    "Family wants the September 2027 intake. Sent the tuition table.",
    "Waiting on attested transcripts before the file can move.",
    "Student asked whether a visa rejection refunds tuition.",
    "Confirmed interest in campus housing and explained the deposit.",
    "Called the parent. They will upload the IELTS certificate this week.",
]


def main() -> None:
    rng = random.Random(7)
    now = utcnow()
    _clear()
    admin_id, counsellor_ids = _users()
    _enquiries(rng, now, counsellor_ids, admin_id)
    _documents(admin_id)
    print("Seed complete.")
    print("Admin:        admin@example.com / Admin123!")
    print("Counsellor:   sara.rahman@example.com / Counsellor123!")
    print("Counsellor:   omar.haddad@example.com / Counsellor123!")
    print(f"Database:     {get_settings().mongodb_db}")


def _clear() -> None:
    for collection in (users(), documents(), chunks(), conversations(), enquiries()):
        collection.delete_many({})


def _users() -> tuple[object, list]:
    now = utcnow()
    accounts = [
        ("Admin User", "admin@example.com", "Admin123!", "admin"),
        ("Sara Rahman", "sara.rahman@example.com", "Counsellor123!", "counsellor"),
        ("Omar Haddad", "omar.haddad@example.com", "Counsellor123!", "counsellor"),
    ]
    ids = []
    for name, email, password, role in accounts:
        result = users().insert_one(
            {
                "name": name,
                "email": email,
                "password_hash": hash_password(password),
                "role": role,
                "created_at": now,
            }
        )
        ids.append(result.inserted_id)
    return ids[0], ids[1:]


def _enquiries(rng: random.Random, now, counsellor_ids: list, admin_id) -> None:
    offsets = list(range(2, 62, 2))
    rng.shuffle(offsets)
    statuses = list(STATUS_PLAN)
    rng.shuffle(statuses)
    for index in range(30):
        status = statuses[index]
        created = now - timedelta(days=offsets[index], hours=rng.randint(0, 10))
        counsellor_id = counsellor_ids[index % len(counsellor_ids)]
        counsellor = users().find_one({"_id": counsellor_id})
        history, final_time = _history(created, status, now, counsellor_id, rng)
        notes = []
        if status != "new":
            notes.append(
                {
                    "author_id": counsellor_id,
                    "author_name": counsellor["name"],
                    "text": NOTE_LINES[index % len(NOTE_LINES)],
                    "created_at": created + timedelta(days=1),
                }
            )
        if status in {"applied", "visa in process", "closed"}:
            notes.append(
                {
                    "author_id": admin_id,
                    "author_name": "Admin User",
                    "text": "Checked the file against the visa checklist before the status moved on.",
                    "created_at": final_time,
                }
            )
        first = FIRST[index]
        last = LAST[index % len(LAST)]
        enquiries().insert_one(
            {
                "student_name": f"{first} {last}",
                "email": f"{first}.{last}{index}@example.com".lower(),
                "phone": f"+971 50 {200 + index:03d} {1000 + index:04d}",
                "nationality": NATIONALITIES[index % len(NATIONALITIES)],
                "course": COURSES[index % len(COURSES)],
                "intake": INTAKES[index % len(INTAKES)],
                "status": status,
                "assigned_counsellor_id": counsellor_id,
                "assigned_counsellor_name": counsellor["name"],
                "notes": notes,
                "status_history": history,
                "created_at": created,
                "updated_at": final_time,
            }
        )


def _history(created, status, now, actor_id, rng: random.Random):
    steps = ORDER[: ORDER.index(status) + 1]
    if len(steps) == 1:
        return [{"status": "new", "changed_at": created, "changed_by": actor_id}], created
    available_days = max(1, int((now - created).total_seconds() // 86400) - 1)
    gaps = []
    remaining = available_days
    for slot in range(len(steps) - 1):
        slots_left = len(steps) - 1 - slot
        if slots_left == 1:
            gap = max(1, remaining)
        else:
            gap = rng.randint(1, max(1, remaining - slots_left))
            remaining -= gap
        gaps.append(gap)
    events = []
    cursor = created
    for step, gap in zip(steps, [0, *gaps]):
        if gap:
            cursor = cursor + timedelta(days=gap)
        if cursor > now:
            cursor = now
        events.append({"status": step, "changed_at": cursor, "changed_by": actor_id})
    return events, cursor


def _documents(admin_id) -> None:
    admin = users().find_one({"_id": admin_id})
    sample_dir = REPO_ROOT / "sample_data"
    for path in sorted(sample_dir.glob("*.md")):
        record = save_upload(path.name, path.read_bytes(), admin)
        process_document(record["id"])
        stored = documents().find_one({"filename": path.name})
        print(f"Document {path.name}: {stored['status']} ({stored.get('chunk_count', 0)} chunks)")
        if stored["status"] == "failed":
            print(f"  reason: {stored.get('error')}")


if __name__ == "__main__":
    main()
