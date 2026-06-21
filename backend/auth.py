"""
认证模块 — JWT Token + bcrypt 密码哈希。
"""

import os
import time
import bcrypt
import jwt
from pathlib import Path
from dotenv import load_dotenv
from fastapi import Request, HTTPException

_env_path = Path(__file__).parent / ".env"
if _env_path.exists():
    load_dotenv(dotenv_path=_env_path)

# ── JWT 配置 ───────────────────────────────────────────────────────────────
JWT_SECRET    = os.getenv("JWT_SECRET", "zhiyuan-dev-secret-change-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_H  = int(os.getenv("JWT_EXPIRE_H", "168"))  # 7 天


# ── 密码 ───────────────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


# ── Token ──────────────────────────────────────────────────────────────────

def create_token(user_id: int, username: str) -> str:
    payload = {
        "sub": str(user_id),
        "name": username,
        "iat": int(time.time()),
        "exp": int(time.time()) + JWT_EXPIRE_H * 3600,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def verify_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


# ── FastAPI 依赖（从请求头提取当前用户）────────────────────────────────────

async def get_current_user(req: Request) -> dict:
    """FastAPI 依赖：从 Authorization 头解析当前用户。未登录 → 401。"""
    auth = req.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "未登录")
    token = auth[7:]
    payload = verify_token(token)
    if payload is None:
        raise HTTPException(401, "Token 已过期或无效")
    return {"user_id": int(payload["sub"]), "username": payload["name"]}
