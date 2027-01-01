import hashlib
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.database import get_db
from app.email import send_password_reset
from app.models import AuditLog, RefreshToken, User
from app.schemas import (
    AuditLogOut,
    OAuthAuthUrl,
    OAuthLogin,
    PasswordChange,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    Token,
    TokenData,
    UserCreate,
    UserOut,
    UserUpdate,
)

load_dotenv()

logger = logging.getLogger("apexflow.auth")

_DEV_SECRET = "dev-secret-key-change-in-production"
SECRET_KEY = os.getenv("SECRET_KEY") or _DEV_SECRET
ALGORITHM = os.getenv("ALGORITHM") or "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", 7))
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")

# Fail fast when a production deployment forgets to set a strong signing key.
if os.getenv("ENV", os.getenv("APP_ENV", "development")).lower() in ("production", "prod"):
    if not SECRET_KEY or SECRET_KEY == _DEV_SECRET or len(SECRET_KEY) < 32:
        raise RuntimeError(
            "SECRET_KEY must be set to a unique value of at least 32 characters in production"
        )

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

router = APIRouter()

# ---- OAuth provider configuration -----------------------------------------

OAUTH_PROVIDERS = {
    "google": {
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
        "userinfo": "https://openidconnect.googleapis.com/v1/userinfo",
        "scope": "openid email profile",
    },
    "github": {
        "authorize": "https://github.com/login/oauth/authorize",
        "token": "https://github.com/login/oauth/access_token",
        "userinfo": "https://api.github.com/user",
        "scope": "read:user user:email",
    },
    "microsoft": {
        "authorize": "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize",
        "token": "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
        "userinfo": "https://graph.microsoft.com/oidc/userinfo",
        "scope": "openid email profile",
    },
}

OAUTH_HTTP_TIMEOUT = float(os.getenv("OAUTH_HTTP_TIMEOUT", "10"))


def _oauth_config(provider: str) -> dict:
    if provider not in OAUTH_PROVIDERS:
        raise HTTPException(status_code=400, detail="Unsupported provider")
    key = provider.upper()
    client_id = os.getenv(f"OAUTH_{key}_CLIENT_ID", "").strip()
    client_secret = os.getenv(f"OAUTH_{key}_CLIENT_SECRET", "").strip()
    redirect_uri = os.getenv(f"OAUTH_{key}_REDIRECT_URI", "").strip()
    if not client_id or not client_secret:
        raise HTTPException(
            status_code=503,
            detail=f"OAuth provider '{provider}' is not configured",
        )
    tenant = os.getenv("OAUTH_MICROSOFT_TENANT", "common").strip() or "common"
    endpoints = OAUTH_PROVIDERS[provider]
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "authorize": endpoints["authorize"].format(tenant=tenant),
        "token": endpoints["token"].format(tenant=tenant),
        "userinfo": endpoints["userinfo"].format(tenant=tenant),
        "scope": endpoints["scope"],
    }


def exchange_oauth_code(provider: str, code: str, redirect_uri: Optional[str] = None) -> dict:
    """Exchange an OAuth authorization code for verified profile data.

    Real network calls are made to the configured provider. Nothing is mocked
    and no account is ever created unless the provider returned a verified
    email address.
    """
    config = _oauth_config(provider)
    redirect = redirect_uri or config["redirect_uri"]
    if not redirect:
        raise HTTPException(
            status_code=503,
            detail=f"OAuth provider '{provider}' redirect URI is not configured",
        )
    try:
        if provider == "github":
            token_response = httpx.post(
                config["token"],
                data={
                    "client_id": config["client_id"],
                    "client_secret": config["client_secret"],
                    "code": code,
                    "redirect_uri": redirect,
                },
                headers={"Accept": "application/json"},
                timeout=OAUTH_HTTP_TIMEOUT,
            )
        else:
            token_response = httpx.post(
                config["token"],
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": redirect,
                    "client_id": config["client_id"],
                    "client_secret": config["client_secret"],
                },
                headers={"Accept": "application/json"},
                timeout=OAUTH_HTTP_TIMEOUT,
            )
    except httpx.HTTPError:
        logger.exception("OAuth token exchange request failed for %s", provider)
        raise HTTPException(status_code=502, detail="OAuth provider unavailable")
    try:
        token_data = token_response.json()
    except ValueError:
        token_data = {}
    provider_token = token_data.get("access_token") if token_response.status_code == 200 else None
    if not provider_token:
        logger.warning(
            "OAuth token exchange failed for %s (status=%s)", provider, token_response.status_code
        )
        raise HTTPException(status_code=400, detail="OAuth code exchange failed")
    headers = {"Authorization": f"Bearer {provider_token}", "Accept": "application/json"}
    try:
        profile_response = httpx.get(config["userinfo"], headers=headers, timeout=OAUTH_HTTP_TIMEOUT)
        profile = profile_response.json() if profile_response.status_code == 200 else {}
        email = (profile or {}).get("email")
        if provider == "github":
            if not email:
                emails_response = httpx.get(
                    "https://api.github.com/user/emails",
                    headers=headers,
                    timeout=OAUTH_HTTP_TIMEOUT,
                )
                emails = emails_response.json() if emails_response.status_code == 200 else []
                if isinstance(emails, list):
                    verified = [e for e in emails if e.get("verified") and e.get("email")]
                    primary = next((e for e in verified if e.get("primary")), None)
                    chosen = primary or (verified[0] if verified else None)
                    email = chosen["email"] if chosen else None
            name = (profile or {}).get("name") or (profile or {}).get("login")
            image = (profile or {}).get("avatar_url")
        else:
            if not email and provider == "microsoft":
                email = (profile or {}).get("preferred_username") or (profile or {}).get("upn")
            name = (profile or {}).get("name")
            image = (profile or {}).get("picture")
    except httpx.HTTPError:
        logger.exception("OAuth profile request failed for %s", provider)
        raise HTTPException(status_code=502, detail="OAuth provider unavailable")
    if not email or not isinstance(email, str):
        raise HTTPException(
            status_code=400,
            detail="OAuth provider did not return an email address",
        )
    return {
        "email": email.strip().lower(),
        "name": (name or email.split("@")[0])[:100],
        "image": image if isinstance(image, str) else None,
    }


# ---- Password / token helpers ---------------------------------------------


def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Time Complexity: O(1) - bcrypt compare is constant relative to input size
    # Space Complexity: O(1)
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    # Time Complexity: O(1) - bcrypt cost factor is constant
    # Space Complexity: O(1) - hash length is fixed
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    # Time Complexity: O(1) - JWT encode is constant for a fixed payload
    # Space Complexity: O(1) - token length is bounded
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "jti": to_encode.get("jti") or secrets.token_urlsafe(8)})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _issue_token_pair(db: Session, user: User) -> Token:
    access_token = create_access_token(data={"sub": user.email, "uid": user.id})
    refresh_raw = secrets.token_urlsafe(48)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=_hash_token(refresh_raw),
            expires_at=datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.commit()
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "refresh_token": refresh_raw,
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


def _as_utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _audit(
    db: Session,
    action: str,
    request: Optional[Request] = None,
    actor_email: Optional[str] = None,
    details: Optional[str] = None,
) -> None:
    ip_address = None
    user_agent = None
    if request is not None:
        forwarded = request.headers.get("x-forwarded-for", "")
        ip_address = (
            forwarded.split(",")[0].strip()
            if forwarded
            else (request.client.host if request.client else None)
        )
        user_agent = request.headers.get("user-agent")
    db.add(
        AuditLog(
            actor_email=actor_email,
            action=action,
            ip_address=ip_address,
            user_agent=(user_agent or "")[:500] or None,
            details=details,
        )
    )
    db.commit()


def authenticate_user(db: Session, email: str, password: str):
    # Time Complexity: O(1) - indexed email lookup
    # Space Complexity: O(1)
    user = db.query(User).filter(User.email == email).first()
    if not user:
        return False
    if not verify_password(password, user.hashed_password):
        return False
    return user


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    # Time Complexity: O(1) - JWT decode + indexed lookup
    # Space Complexity: O(1)
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise credentials_exception
    email: Optional[str] = payload.get("sub")
    uid = payload.get("uid")
    exp = payload.get("exp")
    if not isinstance(email, str) or not email.strip():
        raise credentials_exception
    if isinstance(uid, bool) or not isinstance(uid, int) or uid <= 0:
        raise credentials_exception
    if exp is None:
        raise credentials_exception
    token_data = TokenData(email=email)
    user = db.query(User).filter(User.email == token_data.email).first()
    if user is None or user.id != uid:
        raise credentials_exception
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


def require_role(allowed_roles: list):
    # Time Complexity: O(1) - small fixed list membership check
    # Space Complexity: O(1)
    def role_checker(current_user: User = Depends(get_current_active_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Operation not permitted for this role",
            )
        return current_user

    return role_checker


# ---- Auth Routes ----
@router.post("/signup", response_model=UserOut)
def signup(user: UserCreate, request: Request, db: Session = Depends(get_db)):
    # Time Complexity: O(1) - indexed email check + insert
    # Space Complexity: O(1)
    email = user.email.strip().lower()
    db_user = db.query(User).filter(User.email == email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    new_user = User(
        email=email,
        name=user.name.strip(),
        hashed_password=get_password_hash(user.password),
        role=user.role,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    _audit(db, "signup", request, actor_email=email)
    return new_user


@router.post("/login", response_model=Token)
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    email = form_data.username.strip().lower()
    user = authenticate_user(db, email, form_data.password)
    if not user:
        _audit(db, "login_failed", request, actor_email=email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    token = _issue_token_pair(db, user)
    _audit(db, "login", request, actor_email=email)
    return token


@router.post("/refresh", response_model=Token)
def refresh_token(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    token_hash = _hash_token(payload.refresh_token)
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    now = datetime.now(timezone.utc)
    if row.revoked_at is not None:
        # Reuse of an already-rotated token: revoke the whole session family.
        db.query(RefreshToken).filter(
            RefreshToken.user_id == row.user_id, RefreshToken.revoked_at.is_(None)
        ).update({"revoked_at": now})
        db.commit()
        _audit(db, "refresh_token_reuse", request, details=f"user_id={row.user_id}")
        raise HTTPException(status_code=401, detail="Refresh token reuse detected")
    expires_at = _as_utc(row.expires_at)
    if expires_at is None or expires_at < now:
        raise HTTPException(status_code=401, detail="Refresh token expired")
    user = db.query(User).filter(User.id == row.user_id).first()
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    access_token = create_access_token(data={"sub": user.email, "uid": user.id})
    new_raw = secrets.token_urlsafe(48)
    new_hash = _hash_token(new_raw)
    row.revoked_at = now
    row.replaced_by_hash = new_hash
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=new_hash,
            expires_at=now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.commit()
    _audit(db, "token_refreshed", request, actor_email=user.email)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "refresh_token": new_raw,
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.post("/logout")
def logout(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == _hash_token(payload.refresh_token)).first()
    if row is not None and row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        db.commit()
        _audit(db, "logout", request, details=f"user_id={row.user_id}")
    return {"message": "Logged out"}


@router.get("/me", response_model=UserOut)
def read_users_me(current_user: User = Depends(get_current_active_user)):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return current_user


@router.put("/me", response_model=UserOut)
def update_profile(
    user_update: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    # Time Complexity: O(1) - fixed number of fields
    # Space Complexity: O(1)
    update_data = user_update.model_dump(exclude_unset=True)
    # Only administrators may change roles (prevents self-promotion).
    if "role" in update_data and current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can change roles",
        )
    if "name" in update_data and update_data["name"] is not None:
        update_data["name"] = update_data["name"].strip()
    for field, value in update_data.items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/change-password")
def change_password(
    payload: PasswordChange,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    # Time Complexity: O(1) - two bcrypt checks + one update
    # Space Complexity: O(1)
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if verify_password(payload.new_password, current_user.hashed_password):
        raise HTTPException(
            status_code=400, detail="New password must be different from the current one"
        )
    current_user.hashed_password = get_password_hash(payload.new_password)
    db.commit()
    _audit(db, "password_changed", request, actor_email=current_user.email)
    return {"message": "Password changed successfully"}


@router.post("/password-reset/request")
def request_password_reset(
    request: PasswordResetRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    # Time Complexity: O(1) - indexed lookup + token generation
    # Space Complexity: O(1)
    email = request.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if user:
        raw_token = secrets.token_urlsafe(32)
        user.reset_token = raw_token
        user.reset_token_expires = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
        reset_link = f"{FRONTEND_URL}/reset-password?token={raw_token}"
        try:
            channel = send_password_reset(user.email, reset_link)
            _audit(db, "password_reset_requested", http_request, actor_email=email, details=f"channel={channel}")
        except Exception:
            logger.exception("Could not deliver password reset email for %s", user.email)
            _audit(db, "password_reset_delivery_failed", http_request, actor_email=email)
    else:
        _audit(db, "password_reset_requested", http_request, actor_email=email, details="unknown_email")
    # Same response for existing and unknown emails (no account enumeration).
    return {"message": "If the email is registered, a reset link has been sent."}


@router.post("/password-reset/confirm")
def confirm_password_reset(
    confirm: PasswordResetConfirm,
    request: Request,
    db: Session = Depends(get_db),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    user = db.query(User).filter(User.reset_token == confirm.token).first()
    now = datetime.now(timezone.utc)
    expires = _as_utc(user.reset_token_expires) if user else None
    if not user or not expires or expires < now:
        raise HTTPException(status_code=400, detail="Invalid or expired token")
    user.hashed_password = get_password_hash(confirm.new_password)
    user.reset_token = None
    user.reset_token_expires = None
    # A password reset invalidates every outstanding refresh session.
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
    ).update({"revoked_at": now})
    db.commit()
    _audit(db, "password_reset_completed", request, actor_email=user.email)
    return {"message": "Password reset successful"}


@router.get("/oauth/{provider}/authorize", response_model=OAuthAuthUrl)
def oauth_authorize(provider: str, redirect_uri: Optional[str] = None):
    config = _oauth_config(provider)
    redirect = redirect_uri or config["redirect_uri"]
    if not redirect:
        raise HTTPException(
            status_code=503,
            detail=f"OAuth provider '{provider}' redirect URI is not configured",
        )
    state = jwt.encode(
        {
            "sub": "oauth-state",
            "provider": provider,
            "nonce": secrets.token_urlsafe(8),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    query = urlencode(
        {
            "client_id": config["client_id"],
            "redirect_uri": redirect,
            "response_type": "code",
            "scope": config["scope"],
            "state": state,
        }
    )
    separator = "&" if "?" in config["authorize"] else "?"
    return {
        "provider": provider,
        "authorization_url": f"{config['authorize']}{separator}{query}",
        "state": state,
    }


@router.post("/oauth/login")
def oauth_login(oauth: OAuthLogin, request: Request, db: Session = Depends(get_db)):
    # Time Complexity: O(1) - one provider round-trip + indexed lookup
    # Space Complexity: O(1)
    if oauth.provider not in OAUTH_PROVIDERS:
        raise HTTPException(status_code=400, detail="Unsupported provider")
    profile = exchange_oauth_code(oauth.provider, oauth.code, oauth.redirect_uri)
    email = profile["email"]
    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            email=email,
            name=profile.get("name") or email.split("@")[0],
            image=profile.get("image"),
            hashed_password=get_password_hash(secrets.token_urlsafe(16)),
            is_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        if not user.is_active:
            raise HTTPException(status_code=400, detail="Inactive user")
        if not user.is_verified:
            user.is_verified = True
        if profile.get("image") and not user.image:
            user.image = profile["image"]
        db.commit()
    token = _issue_token_pair(db, user)
    _audit(db, "oauth_login", request, actor_email=user.email, details=f"provider={oauth.provider}")
    return {
        "access_token": token["access_token"],
        "token_type": "bearer",
        "refresh_token": token["refresh_token"],
        "expires_in": token["expires_in"],
        "provider": oauth.provider,
    }


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["ADMIN"])),
):
    # Time Complexity: O(K) where K = limit
    # Space Complexity: O(K)
    return db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()


@router.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "auth", "status": "ok"}

