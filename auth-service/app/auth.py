import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import (
    OAuthLogin,
    PasswordChange,
    PasswordResetConfirm,
    PasswordResetRequest,
    Token,
    TokenData,
    UserCreate,
    UserOut,
    UserUpdate,
)

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))

if not SECRET_KEY:
    SECRET_KEY = "dev-secret-key-change-in-production"
if not ALGORITHM:
    ALGORITHM = "HS256"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

router = APIRouter()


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
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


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
        email: Optional[str] = payload.get("sub")
        if email is None:
            raise credentials_exception
        token_data = TokenData(email=email)
    except JWTError:
        raise credentials_exception
    user = db.query(User).filter(User.email == token_data.email).first()
    if user is None:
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
def signup(user: UserCreate, db: Session = Depends(get_db)):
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
    return new_user


@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    email = form_data.username.strip().lower()
    user = authenticate_user(db, email, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    access_token = create_access_token(data={"sub": user.email, "uid": user.id})
    return {"access_token": access_token, "token_type": "bearer"}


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
    return {"message": "Password changed successfully"}


@router.post("/password-reset/request")
def request_password_reset(
    request: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    # Time Complexity: O(1) - indexed lookup + token generation
    # Space Complexity: O(1)
    email = request.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if user:
        user.reset_token = secrets.token_urlsafe(32)
        user.reset_token_expires = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
        # In production the token is delivered by email. It is never returned
        # in the HTTP response, so the endpoint cannot be used to take over
        # an account.
    # Same response for existing and unknown emails (no account enumeration).
    return {"message": "If the email is registered, a reset link has been sent."}


@router.post("/password-reset/confirm")
def confirm_password_reset(
    confirm: PasswordResetConfirm,
    db: Session = Depends(get_db),
):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    user = db.query(User).filter(User.reset_token == confirm.token).first()
    now = datetime.now(timezone.utc)
    expires = user.reset_token_expires if user else None
    if expires is not None and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if not user or not expires or expires < now:
        raise HTTPException(status_code=400, detail="Invalid or expired token")
    user.hashed_password = get_password_hash(confirm.new_password)
    user.reset_token = None
    user.reset_token_expires = None
    db.commit()
    return {"message": "Password reset successful"}


@router.post("/oauth/login")
def oauth_login(oauth: OAuthLogin, db: Session = Depends(get_db)):
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    # Mock OAuth - in production, exchange the code with the provider.
    if oauth.provider not in ["google", "github", "microsoft"]:
        raise HTTPException(status_code=400, detail="Unsupported provider")
    email = f"{oauth.provider}_user@example.com"
    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            email=email,
            name=f"{oauth.provider.title()} User",
            hashed_password=get_password_hash(secrets.token_urlsafe(16)),
            is_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    access_token = create_access_token(data={"sub": user.email, "uid": user.id})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "provider": oauth.provider,
    }


@router.get("/health")
def health():
    # Time Complexity: O(1)
    # Space Complexity: O(1)
    return {"service": "auth", "status": "ok"}
