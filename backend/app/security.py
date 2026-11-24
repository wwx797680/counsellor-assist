from datetime import timedelta

import bcrypt
import jwt
from bson import ObjectId
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.database import users
from app.errors import AppError

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_token(user: dict) -> str:
    settings = get_settings()
    from app.database import utcnow

    now = utcnow()
    payload = {
        "sub": str(user["_id"]),
        "role": user["role"],
        "exp": now + timedelta(minutes=settings.jwt_expires_minutes),
        "iat": now,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(401, "unauthorized", "Missing bearer token")
    settings = get_settings()
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise AppError(401, "unauthorized", "Invalid or expired token") from exc
    subject = str(payload.get("sub", ""))
    if not ObjectId.is_valid(subject):
        raise AppError(401, "unauthorized", "Invalid or expired token")
    user = users().find_one({"_id": ObjectId(subject)})
    if user is None:
        raise AppError(401, "unauthorized", "User no longer exists")
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") != "admin":
        raise AppError(403, "forbidden", "This action is limited to admins")
    return user
