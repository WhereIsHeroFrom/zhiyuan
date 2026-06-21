"""
请求/响应模型（Pydantic）
"""

from pydantic import BaseModel
from typing import Optional


# ── Auth ───────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    token: str
    user_id: int
    username: str


# ── Profile ────────────────────────────────────────────────────────────────

class ProfileUpdate(BaseModel):
    province: str = ""
    score: int = 0
    rank: int = 0
    subjects: list[str] = []
    preferences: dict = {}


class ProfileResponse(BaseModel):
    avatarText: str = ""
    userName: str = ""
    userDetail: str = ""
    planBadge: str = ""
    # 保存的考生信息（下次打开自动填充）
    savedProfile: Optional[dict] = None


# ── Plan ───────────────────────────────────────────────────────────────────

class GeneratePlanRequest(BaseModel):
    province: str
    score: int
    rank: int
    subjects: list[str] = []
    preferences: dict = {}


class SwapRequest(BaseModel):
    school_id: str
