from fastapi import APIRouter, Depends

from app.database import users
from app.errors import AppError
from app.schemas import LoginRequest
from app.security import create_token, get_current_user, verify_password

router = APIRouter(tags=["auth"])


@router.post("/auth/login")
def login(payload: LoginRequest) -> dict:
    user = users().find_one({"email": payload.email.lower()})
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise AppError(401, "unauthorized", "Email or password is incorrect")
    return {
        "token": create_token(user),
        "id": str(user["_id"]),
        "role": user["role"],
        "name": user["name"],
        "email": user["email"],
    }


@router.get("/users/counsellors")
def list_counsellors(_: dict = Depends(get_current_user)) -> list[dict]:
    rows = users().find({"role": "counsellor"}).sort("name", 1)
    return [{"id": str(row["_id"]), "name": row["name"], "email": row["email"]} for row in rows]
