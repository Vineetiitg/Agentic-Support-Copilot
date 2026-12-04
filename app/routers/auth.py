from datetime import timedelta

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.auth.models import RegisterRequest, Token, UserContext
from app.auth.security import authenticate_user, create_access_token, register_user, resolve_user
from app.core.config import settings
from app.core.errors import CopilotError

router = APIRouter()


@router.post("/auth/login", response_model=Token)
async def login_endpoint(form_data: OAuth2PasswordRequestForm = Depends()):
    user = await authenticate_user(form_data.username, form_data.password)
    if not user:
        raise CopilotError("Incorrect username or password", status_code=401)

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["username"], "role": user["role"]}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer", "role": user["role"]}


@router.post("/auth/register", response_model=Token, status_code=201)
async def register_endpoint(payload: RegisterRequest):
    user = await register_user(payload.username, payload.password, role="user")
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["username"], "role": user["role"]}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer", "role": user["role"]}


@router.get("/auth/me", response_model=UserContext)
async def me_endpoint(user: UserContext = Depends(resolve_user)):
    return user
