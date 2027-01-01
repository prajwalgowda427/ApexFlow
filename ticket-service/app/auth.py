import os

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.database import get_db

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")

if not SECRET_KEY:
    SECRET_KEY = "dev-secret-key-change-in-production"
if not ALGORITHM:
    ALGORITHM = "HS256"

# Fail fast when a production deployment forgets to set a strong signing key.
if os.getenv("ENV", os.getenv("APP_ENV", "development")).lower() in ("production", "prod"):
    if not SECRET_KEY or SECRET_KEY == "dev-secret-key-change-in-production" or len(SECRET_KEY) < 32:
        raise RuntimeError(
            "SECRET_KEY must be set to a unique value of at least 32 characters in production"
        )

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def decode_access_token(token: str) -> dict:
    """Decode and validate the claims required by every service.

    A token is only accepted when it has a non-empty string subject, a
    positive integer ``uid`` and an expiry (``exp``). The old claims-only
    behaviour accepted blank subjects and silently defaulted a missing ``uid``
    to user 1, which allowed caller spoofing.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise credentials_exception
    email = payload.get("sub")
    uid = payload.get("uid")
    exp = payload.get("exp")
    if not isinstance(email, str) or not email.strip():
        raise credentials_exception
    if isinstance(uid, bool) or not isinstance(uid, int) or uid <= 0:
        raise credentials_exception
    if exp is None:
        raise credentials_exception
    return {"email": email, "id": uid}


def get_current_active_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> dict:
    # Time Complexity: O(1) - JWT decode
    # Space Complexity: O(1)
    return decode_access_token(token)


# Time Complexity: O(1)
# Space Complexity: O(1)

