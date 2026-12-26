"""
Demo-level authentication: hashed passwords and short-lived JWTs.

The identity used everywhere else in the app comes from the verified token,
never from the request body and never from the LLM.
"""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.database import fetch_one

# Without JWT_SECRET a random one is generated, so a public default can never
# be used to forge tokens. The downside: a restart logs everyone out.
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_hex(32)
JWT_ALGORITHM = "HS256"
TOKEN_TTL = timedelta(hours=8)
PBKDF2_ITERATIONS = 600_000

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PBKDF2_ITERATIONS)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt = stored.split("$", 1)[0]
    return hmac.compare_digest(hash_password(password, salt), stored)


def authenticate(username: str, password: str) -> dict | None:
    user = fetch_one("SELECT * FROM users WHERE username = ?", (username,))
    if not user or not verify_password(password, user["password_hash"]):
        return None
    return {"username": user["username"], "role": user["role"], "customer_id": user["customer_id"]}


def create_token(user: dict) -> str:
    payload = {
        "sub": user["username"],
        "role": user["role"],
        "customer_id": user["customer_id"],
        "exp": datetime.now(timezone.utc) + TOKEN_TTL,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    unauthorized = HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    if cred is None:
        raise unauthorized
    try:
        payload = jwt.decode(
            cred.credentials,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        raise unauthorized
    return {"username": payload["sub"], "role": payload.get("role"), "customer_id": payload.get("customer_id")}


def require_customer(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "customer" or not user["customer_id"]:
        raise HTTPException(403, "Only customers can submit tickets")
    return user


def require_operator(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "operator":
        raise HTTPException(403, "Only operators can approve or reject refunds")
    return user
