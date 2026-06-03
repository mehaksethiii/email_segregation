"""
Authentication API routes.
POST /api/auth/login  — returns JWT token
GET  /api/auth/me     — returns current user info
POST /api/auth/logout — client just discards token
"""

from fastapi import APIRouter, HTTPException, Depends, Cookie, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
from app.auth.auth import authenticate_user, create_token, get_current_user, register_user

auth_router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


class SignupRequest(BaseModel):
    username: str
    password: str
    confirm_password: str


def get_token_from_header(authorization: Optional[str] = Header(None)) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return None


def require_auth(authorization: Optional[str] = Header(None)) -> dict:
    token = get_token_from_header(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    user = get_current_user(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


@auth_router.post("/login")
def login(req: LoginRequest):
    user = authenticate_user(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_token(user["username"], user["role"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": user["username"],
        "role": user["role"],
        "expires_in": 8 * 3600,
    }


@auth_router.post("/signup")
def signup(req: SignupRequest):
    if req.password != req.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")
    result = register_user(req.username, req.password)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["error"])
    # Auto-login after signup — return token immediately
    token = create_token(result["username"], result["role"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": result["username"],
        "role": result["role"],
        "expires_in": 8 * 3600,
        "message": "Account created successfully",
    }


@auth_router.get("/me")
def me(user: dict = Depends(require_auth)):
    return user


@auth_router.post("/logout")
def logout():
    return {"message": "Logged out. Discard your token."}
