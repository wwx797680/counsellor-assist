import os

os.environ["MONGODB_DB"] = "counsellor_assist_test"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["LLM_PROVIDER"] = "extractive"
os.environ["EMBEDDING_PROVIDER"] = "local"

import pytest
from fastapi.testclient import TestClient

from app.database import get_client
from app.main import app


def mongo_available() -> bool:
    try:
        get_client().admin.command("ping")
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not mongo_available(), reason="MongoDB is not running")


@pytest.fixture()
def client():
    from app.database import chunks, conversations, documents, enquiries, users

    for collection in (users(), documents(), chunks(), conversations(), enquiries()):
        collection.delete_many({})
    with TestClient(app) as test_client:
        yield test_client
    for collection in (users(), documents(), chunks(), conversations(), enquiries()):
        collection.delete_many({})


def create_user(name: str, email: str, password: str, role: str) -> str:
    from app.database import users, utcnow
    from app.security import hash_password

    result = users().insert_one(
        {
            "name": name,
            "email": email,
            "password_hash": hash_password(password),
            "role": role,
            "created_at": utcnow(),
        }
    )
    return str(result.inserted_id)


def login(client: TestClient, email: str, password: str) -> str:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    body = response.json()
    assert "token" in body
    assert "role" in body
    return body["token"]
