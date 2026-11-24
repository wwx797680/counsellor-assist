import re
from datetime import datetime, timedelta, timezone

from app.database import enquiries, iso, parse_object_id, users, utcnow
from app.errors import AppError
from app.schemas import EnquiryCreate, EnquiryUpdate

STATUS_ORDER = ["new", "contacted", "documents pending", "applied", "visa in process", "closed"]


def create_enquiry(user: dict, payload: EnquiryCreate) -> dict:
    counsellor = _counsellor(payload.assigned_counsellor_id)
    now = utcnow()
    status = payload.status.value
    history = [{"status": "new", "changed_at": now, "changed_by": user["_id"]}]
    if status != "new":
        history.append({"status": status, "changed_at": now, "changed_by": user["_id"]})
    notes = []
    if payload.note and payload.note.strip():
        notes.append(_note(user, payload.note.strip(), now))
    record = {
        "student_name": payload.student_name.strip(),
        "email": payload.email.lower(),
        "phone": payload.phone.strip(),
        "nationality": payload.nationality.strip(),
        "course": payload.course.strip(),
        "intake": payload.intake.strip(),
        "status": status,
        "assigned_counsellor_id": counsellor["_id"],
        "assigned_counsellor_name": counsellor["name"],
        "notes": notes,
        "status_history": history,
        "created_at": now,
        "updated_at": now,
    }
    result = enquiries().insert_one(record)
    record["_id"] = result.inserted_id
    return _public_enquiry(record, include_history=True)


def list_enquiries(
    status: str | None,
    course: str | None,
    nationality: str | None,
    assigned_counsellor_id: str | None,
    date_from: str | None,
    date_to: str | None,
    q: str | None,
    page: int,
    page_size: int,
) -> dict:
    query: dict = {}
    if status:
        query["status"] = status
    if course:
        query["course"] = course
    if nationality:
        query["nationality"] = nationality
    if assigned_counsellor_id:
        query["assigned_counsellor_id"] = parse_object_id(assigned_counsellor_id, "Counsellor")
    created: dict = {}
    if date_from:
        created["$gte"] = _parse_day(date_from)
    if date_to:
        created["$lt"] = _parse_day(date_to) + timedelta(days=1)
    if created:
        query["created_at"] = created
    if q and q.strip():
        pattern = re.escape(q.strip())
        query["$or"] = [
            {"student_name": {"$regex": pattern, "$options": "i"}},
            {"email": {"$regex": pattern, "$options": "i"}},
        ]
    total = enquiries().count_documents(query)
    skip = (page - 1) * page_size
    rows = enquiries().find(query).sort("created_at", -1).skip(skip).limit(page_size)
    return {
        "items": [_public_enquiry(row, include_history=False) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


def get_enquiry(enquiry_id: str) -> dict:
    row = enquiries().find_one({"_id": parse_object_id(enquiry_id, "Enquiry")})
    if row is None:
        raise AppError(404, "not_found", "Enquiry not found")
    return _public_enquiry(row, include_history=True)


def update_enquiry(user: dict, enquiry_id: str, payload: EnquiryUpdate) -> dict:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise AppError(422, "validation_error", "Provide a field, a status, or a note to update")
    object_id = parse_object_id(enquiry_id, "Enquiry")
    row = enquiries().find_one({"_id": object_id})
    if row is None:
        raise AppError(404, "not_found", "Enquiry not found")
    now = utcnow()
    updates: dict = {"updated_at": now}
    for field in ("student_name", "phone", "nationality", "course", "intake"):
        if field in changes and changes[field] is not None:
            updates[field] = changes[field].strip()
    if changes.get("email"):
        updates["email"] = changes["email"].lower()
    if changes.get("assigned_counsellor_id"):
        counsellor = _counsellor(changes["assigned_counsellor_id"])
        updates["assigned_counsellor_id"] = counsellor["_id"]
        updates["assigned_counsellor_name"] = counsellor["name"]
    push: dict = {}
    if changes.get("status") and changes["status"].value != row["status"]:
        updates["status"] = changes["status"].value
        push["status_history"] = {
            "status": changes["status"].value,
            "changed_at": now,
            "changed_by": user["_id"],
        }
    if changes.get("note") and changes["note"].strip():
        push["notes"] = _note(user, changes["note"].strip(), now)
    operation: dict = {"$set": updates}
    if push:
        operation["$push"] = push
    enquiries().update_one({"_id": object_id}, operation)
    return get_enquiry(enquiry_id)


def facets() -> dict:
    return {
        "statuses": STATUS_ORDER,
        "courses": sorted(enquiries().distinct("course")),
        "nationalities": sorted(enquiries().distinct("nationality")),
        "counsellors": _counsellor_options(),
    }


def _counsellor(counsellor_id: str) -> dict:
    counsellor = users().find_one({"_id": parse_object_id(counsellor_id, "Counsellor"), "role": "counsellor"})
    if counsellor is None:
        raise AppError(422, "validation_error", "Assigned counsellor must be a counsellor account")
    return counsellor


def _counsellor_options() -> list[dict]:
    rows = users().find({"role": "counsellor"}).sort("name", 1)
    return [{"id": str(row["_id"]), "name": row["name"]} for row in rows]


def _note(user: dict, text: str, when: datetime) -> dict:
    return {
        "author_id": user["_id"],
        "author_name": user["name"],
        "text": text,
        "created_at": when,
    }


def _parse_day(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise AppError(422, "validation_error", "Dates must use YYYY-MM-DD") from exc


def _public_enquiry(row: dict, include_history: bool) -> dict:
    payload = {
        "id": str(row["_id"]),
        "student_name": row["student_name"],
        "email": row["email"],
        "phone": row["phone"],
        "nationality": row["nationality"],
        "course": row["course"],
        "intake": row["intake"],
        "status": row["status"],
        "assigned_counsellor_id": str(row["assigned_counsellor_id"]),
        "assigned_counsellor_name": row.get("assigned_counsellor_name", ""),
        "note_count": len(row.get("notes", [])),
        "created_at": iso(row.get("created_at")),
        "updated_at": iso(row.get("updated_at")),
    }
    if include_history:
        payload["notes"] = [
            {
                "author_id": str(note["author_id"]),
                "author_name": note["author_name"],
                "text": note["text"],
                "created_at": iso(note["created_at"]),
            }
            for note in row.get("notes", [])
        ]
        payload["status_history"] = [
            {
                "status": event["status"],
                "changed_at": iso(event["changed_at"]),
                "changed_by": str(event["changed_by"]),
            }
            for event in row.get("status_history", [])
        ]
    return payload
