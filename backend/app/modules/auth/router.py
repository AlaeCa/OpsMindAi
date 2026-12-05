from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.models import AuditLog, User
from app.core.security import (
    create_token,
    decode_token,
    get_current_user,
    hash_password,
    record_audit_log,
    require_roles,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=255)
    role: str = Field(default="devops")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: dict


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=TokenResponse)
async def register(payload: RegisterRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    allowed_self_roles = {"viewer", "developer", "devops", "sre", "admin"}
    role = payload.role if payload.role in allowed_self_roles else "viewer"
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=role,
    )
    db.add(user)
    await db.flush()
    await record_audit_log(
        db, user_id=user.id, event_type="user.registered", resource_type="user", resource_id=user.id
    )
    await db.commit()

    return TokenResponse(
        access_token=create_token(user.id, user.role, "access"),
        refresh_token=create_token(user.id, user.role, "refresh"),
        user={"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )

    await record_audit_log(
        db, user_id=user.id, event_type="user.login", resource_type="user", resource_id=user.id
    )
    await db.commit()
    return TokenResponse(
        access_token=create_token(user.id, user.role, "access"),
        refresh_token=create_token(user.id, user.role, "refresh"),
        user={"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    decoded = decode_token(payload.refresh_token)
    if decoded.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )
    res = await db.execute(select(User).where(User.id == decoded.get("sub")))
    user = res.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return TokenResponse(
        access_token=create_token(user.id, user.role, "access"),
        refresh_token=create_token(user.id, user.role, "refresh"),
        user={"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
    )


@router.post("/logout")
async def logout(
    user: Annotated[User, Depends(get_current_user)], db: Annotated[AsyncSession, Depends(get_db)]
):
    await record_audit_log(
        db, user_id=user.id, event_type="user.logout", resource_type="user", resource_id=user.id
    )
    await db.commit()
    return {"status": "logged_out"}


@router.get("/me")
async def get_me(user: Annotated[User, Depends(get_current_user)]):
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}


@router.get("/audit-logs")
async def list_audit_logs(
    _user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = 100,
):
    res = await db.execute(
        select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(min(limit, 200))
    )
    logs = res.scalars().all()
    return [
        {
            "id": log_row.id,
            "user_id": log_row.user_id,
            "event_type": log_row.event_type,
            "resource_type": log_row.resource_type,
            "resource_id": log_row.resource_id,
            "details": log_row.details,
            "timestamp": log_row.timestamp.isoformat(),
        }
        for log_row in logs
    ]
