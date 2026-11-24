from tests.conftest import create_user, login


def test_login_returns_token_and_role(client):
    create_user("Admin User", "admin@example.com", "Admin123!", "admin")
    response = client.post("/auth/login", json={"email": "admin@example.com", "password": "Admin123!"})
    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "admin"
    assert body["token"]


def test_login_rejects_a_wrong_password(client):
    create_user("Admin User", "admin@example.com", "Admin123!", "admin")
    response = client.post("/auth/login", json={"email": "admin@example.com", "password": "nope"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_validation_errors_share_one_shape(client):
    response = client.post("/auth/login", json={})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["message"]


def test_counsellor_cannot_upload_or_delete(client):
    create_user("Sara Rahman", "sara.rahman@example.com", "Counsellor123!", "counsellor")
    token = login(client, "sara.rahman@example.com", "Counsellor123!")
    upload = client.post(
        "/documents",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("notes.md", b"# Hello\n\nA visa note.", "text/markdown")},
    )
    assert upload.status_code == 403
    assert upload.json()["error"]["code"] == "forbidden"
    delete = client.delete("/documents/651111111111111111111111", headers={"Authorization": f"Bearer {token}"})
    assert delete.status_code == 403
