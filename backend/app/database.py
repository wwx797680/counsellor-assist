from datetime import datetime, timezone

from bson import ObjectId
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.config import get_settings
from app.errors import AppError

_client: MongoClient | None = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=4000)
    return _client


def get_db() -> Database:
    return get_client()[get_settings().mongodb_db]


def users() -> Collection:
    return get_db()["users"]


def documents() -> Collection:
    return get_db()["documents"]


def chunks() -> Collection:
    return get_db()["chunks"]


def conversations() -> Collection:
    return get_db()["conversations"]


def enquiries() -> Collection:
    return get_db()["enquiries"]


def ensure_indexes() -> None:
    users().create_index("email", unique=True)
    documents().create_index("status")
    documents().create_index("created_at")
    chunks().create_index("document_id")
    conversations().create_index([("user_id", 1), ("updated_at", -1)])
    enquiries().create_index("status")
    enquiries().create_index("course")
    enquiries().create_index("nationality")
    enquiries().create_index("assigned_counsellor_id")
    enquiries().create_index("created_at")
    enquiries().create_index("student_name")
    enquiries().create_index("email")


def parse_object_id(value: str, label: str) -> ObjectId:
    if not value or not ObjectId.is_valid(value):
        raise AppError(404, "not_found", f"{label} not found")
    return ObjectId(value)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()
