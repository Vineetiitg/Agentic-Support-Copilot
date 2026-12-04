import jwt
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext

from sqlalchemy import select

from app.auth.models import UserContext
from app.core.config import settings
from app.core.errors import CopilotError
from app.core.logging import logger

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)

# In-memory fallback used only if relational database is temporarily unreachable
USERS = {
    "admin": {"password_hash": pwd_context.hash("admin123"), "role": "admin"},
    "user": {"password_hash": pwd_context.hash("user123"), "role": "user"}
}


def hash_password(plain_password: str) -> str:
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


async def authenticate_user(username: str, password: str) -> Optional[dict]:
    """Authenticate against the relational database, with safe fallback to static defaults."""
    try:
        from app.auth.database import UserRecord, get_db_session

        async with get_db_session() as session:
            record = await session.scalar(select(UserRecord).where(UserRecord.username == username))
            if record and record.is_active and verify_password(password, record.password_hash):
                return {"username": record.username, "role": record.role}
            if record is not None:
                return None
    except Exception as exc:
        logger.warning(f"Database authentication lookup failed ({exc}); using fallback credentials.")
        user = USERS.get(username)
        if user and verify_password(password, user["password_hash"]):
            return {"username": username, "role": user["role"]}
    return None


async def register_user(username: str, password: str, role: str = "user") -> dict:
    """Create a persistent user record in PostgreSQL/SQLite."""
    from app.auth.database import UserRecord, get_db_session

    clean_username = username.strip()
    if len(clean_username) < 3:
        raise CopilotError("Username must be at least 3 characters long.", status_code=400)
    if len(password) < 6:
        raise CopilotError("Password must be at least 6 characters long.", status_code=400)

    async with get_db_session() as session:
        existing = await session.scalar(select(UserRecord).where(UserRecord.username == clean_username))
        if existing is not None:
            raise CopilotError("Username already exists.", status_code=409)
        record = UserRecord(
            username=clean_username,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        session.add(record)
        await session.flush()
        return {"username": record.username, "role": record.role}


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")


def resolve_user(token: str | None = Depends(oauth2_scheme)) -> UserContext:
    """Resolve user from JWT. Returns guest only when auth is disabled."""
    if not settings.AUTH_ENABLED:
        return UserContext(role="admin", user_id="local-dev")
    if not token:
        raise CopilotError("Authentication required. Please provide a valid token.", status_code=401)
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        username: str | None = payload.get("sub")
        role: str | None = payload.get("role")
        if username is None or role is None:
            raise CopilotError("Invalid token payload.", status_code=401)
        return UserContext(role=role, user_id=username)
    except jwt.ExpiredSignatureError:
        raise CopilotError("Token has expired. Please log in again.", status_code=401)
    except jwt.PyJWTError:
        raise CopilotError("Invalid authentication token.", status_code=401)


def resolve_user_optional(token: str | None = Depends(oauth2_scheme)) -> UserContext:
    """Resolve user from JWT. Returns guest if no token provided (for public endpoints)."""
    if not settings.AUTH_ENABLED:
        return UserContext(role="admin", user_id="local-dev")
    if not token:
        return UserContext(role="guest", user_id="guest")
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        username = payload.get("sub")
        role = payload.get("role")
        if username and role:
            return UserContext(role=role, user_id=username)
    except jwt.PyJWTError:
        pass
    return UserContext(role="guest", user_id="guest")


def require_admin(user: UserContext = Depends(resolve_user)) -> None:
    if user.role != "admin":
        raise CopilotError("Admin role required.", status_code=403)
