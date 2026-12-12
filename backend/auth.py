import hashlib
import secrets
from datetime import datetime, timedelta
from database import get_prisma

# Password hashing using PBKDF2
SALT = b'university_feedback_salt'

def hash_password(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    hash_obj = hashlib.pbkdf2_hmac('sha256', pwd_bytes, SALT, 100000)
    return hash_obj.hex()

def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash

async def create_session(user_id: int) -> str:
    prisma = get_prisma()
    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(hours=24)
    
    session = await prisma.session.create({
        "user_id": user_id,
        "token": token,
        "expires_at": expires_at
    })
    return token

async def get_user_by_token(token: str):
    prisma = get_prisma()
    session = await prisma.session.find_first(
        where={
            "token": token,
            "expires_at": {"gt": datetime.utcnow()}
        },
        include={"user": True}
    )
    
    if session:
        return session.user
    return None

async def delete_session(token: str):
    """Delete a session (logout)."""
    prisma = get_prisma()
    await prisma.session.delete_many(where={"token": token})

def check_role(user_role: str, allowed_roles: list) -> bool:
    return user_role in allowed_roles
