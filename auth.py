from datetime import datetime, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE
from database import SessionLocal
import db_models

pwd_context = CryptContext(schemes=['bcrypt'], deprecated='auto')
oauth2_scheme = OAuth2PasswordBearer(tokenUrl='/auth/login')

# ── Database dependency ──────────────────────────────
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Password helpers ─────────────────────────────────
def hash_password(plain_password: str) -> str:
    return pwd_context.hash(plain_password)
 
 
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# Token helpers
def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + ACCESS_TOKEN_EXPIRE
    to_encode.update({'exp': expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get('sub')
        return username
    except JWTError:
        return None
    
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> db_models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail='Invalid or expired token',
        headers={'WWW-Authenticate': 'Bearer'},
    )
    username = decode_token(token)
    if username is None:
        raise credentials_exception
    
    user = db.query(db_models.User).filter(
        db_models.User.username == username
    ).first()
    if user is None:
        raise credentials_exception
    return user

def require_pro(
    current_user: db_models.User = Depends(get_current_user)
) -> db_models.User:
    if current_user.tier != 'pro':
        raise HTTPException(
            status_code=403,
            detail='This endpoint requires a Pro subscription'
        )
    return current_user
 
def require_tier(minimum_tier: str):
    tier_levels = {'free': 0, 'pro': 1, 'enterprise': 2}
    def check_tier(
        current_user: db_models.User = Depends(get_current_user)
    ) -> db_models.User:
        if tier_levels.get(current_user.tier, 0) < tier_levels.get(minimum_tier, 0):
            raise HTTPException(status_code=403,
                detail=f'Requires {minimum_tier} tier or above')
        return current_user
    return check_tier