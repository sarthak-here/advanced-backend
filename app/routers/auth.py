from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.user import UserCreate, UserResponse
from app.schemas.token import Token
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user. Returns the created user (no password)."""
    return await AuthService(db).register(data)


@router.post("/login", response_model=Token)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and receive JWT access + refresh tokens."""
    return await AuthService(db).login(data.email, data.password)


@router.post("/refresh", response_model=Token)
async def refresh(data: RefreshRequest):
    """Exchange a valid refresh token for a new token pair (rotation)."""
    return AuthService.refresh(data.refresh_token)
