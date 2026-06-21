import logging
import os
import time
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import uvicorn
import json

# 日志模块（控制台 + 定时写盘）
import logger  # noqa: F401 — 导入即完成配置
logger = logging.getLogger("main")

# 导入数据
from data import PROVINCES, PROVINCE_EXAM_CONFIG
from test import SCHOOLS, MOCK_PLAN, ADMISSION_HISTORY

# LLM 集成
from config import LLM_ENABLED, MODEL, BASE_URL
from prompt_builder import SYSTEM_PROMPT, build_user_prompt
from llm_client import chat_json

# 数据库 & 认证
from database import init_db, execute, fetchone, fetchall
from auth import hash_password, verify_password, create_token, get_current_user
from models import (
    RegisterRequest, LoginRequest, TokenResponse,
    ProfileUpdate, ProfileResponse,
    GeneratePlanRequest, SwapRequest,
)

app = FastAPI(title="智愿志愿助手 API", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ═══════════════════════════════════════════════════════════════════════════
#  请求日志中间件（实时控制台 + 写盘）
# ═══════════════════════════════════════════════════════════════════════════

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """记录每个请求的方法、路径、状态码、耗时、客户端 IP"""
    start = time.time()
    response = await call_next(request)
    dur_ms = (time.time() - start) * 1000
    logging.getLogger("access").info(
        "%-15s | %-7s | %-30s | %s | %6.1fms",
        request.client.host if request.client else "?",
        request.method,
        request.url.path,
        response.status_code,
        dur_ms,
    )
    return response


# ═══════════════════════════════════════════════════════════════════════════
#  启动事件：建表
# ═══════════════════════════════════════════════════════════════════════════

@app.on_event("startup")
def on_startup():
    init_db()


# ═══════════════════════════════════════════════════════════════════════════
#  辅助
# ═══════════════════════════════════════════════════════════════════════════

async def _opt_user(req: Request) -> dict | None:
    """可选用户：Token 有效返回 user，无效或不存在返回 None"""
    auth = req.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    from auth import verify_token
    payload = verify_token(auth[7:])
    if payload is None:
        return None
    return {"user_id": int(payload["sub"]), "username": payload["name"]}


# ═══════════════════════════════════════════════════════════════════════════
#  认证路由
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/auth/register", response_model=TokenResponse)
def register(req: RegisterRequest):
    """用户注册 → 自动登录 → 返回 JWT Token"""
    if len(req.username) < 2 or len(req.username) > 32:
        raise HTTPException(400, "用户名需 2-32 个字符")
    if len(req.password) < 6:
        raise HTTPException(400, "密码至少 6 位")

    existing = fetchone("SELECT id FROM users WHERE username = ?", (req.username,))
    if existing:
        raise HTTPException(400, "用户名已被注册")

    existing = fetchone("SELECT id FROM users WHERE email = ?", (req.email,))
    if existing:
        raise HTTPException(400, "邮箱已被注册")

    pw_hash = hash_password(req.password)
    user_id = execute(
        "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
        (req.username, req.email, pw_hash),
    )
    token = create_token(user_id, req.username)
    logger.info("新用户注册 | id=%d name=%s", user_id, req.username)
    return TokenResponse(token=token, user_id=user_id, username=req.username)


@app.post("/api/auth/login", response_model=TokenResponse)
def login(req: LoginRequest):
    """用户登录 → 返回 JWT Token"""
    user = fetchone(
        "SELECT id, username, password_hash FROM users WHERE username = ?",
        (req.username,),
    )
    if not user:
        raise HTTPException(401, "用户名或密码错误")

    if not verify_password(req.password, user["password_hash"]):
        raise HTTPException(401, "用户名或密码错误")

    token = create_token(user["id"], user["username"])
    return TokenResponse(token=token, user_id=user["id"], username=user["username"])


# ═══════════════════════════════════════════════════════════════════════════
#  用户信息路由
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/api/user/profile")
def get_profile(user: dict | None = Depends(_opt_user)):
    """获取用户信息 + 已保存的考生数据。未登录返回默认空壳。"""
    if user is None:
        # 未登录：返回空结构，前端显示默认信息
        return ProfileResponse(
            userName="未登录",
            userDetail="登录后可保存信息",
        )

    uid = user["user_id"]
    u = fetchone("SELECT username, email FROM users WHERE id = ?", (uid,))
    p = fetchone("SELECT province, score, rank, subjects, preferences FROM user_profiles WHERE user_id = ?", (uid,))
    plan_count = fetchone("SELECT COUNT(*) AS cnt FROM user_plans WHERE user_id = ?", (uid,))

    detail = "未填写考生信息"
    saved = None
    if p and p.get("province"):
        subjects = json.loads(p.get("subjects", "[]"))
        detail = f"{p['province']} · {p['score']}分 · 排名{p['rank']}"
        saved = {
            "province": p["province"],
            "score": p["score"],
            "rank": p["rank"],
            "subjects": subjects,
            "preferences": json.loads(p.get("preferences", "{}")),
        }

    return ProfileResponse(
        avatarText=u["username"][0].upper() if u else "?",
        userName=u["username"] if u else "?",
        userDetail=detail,
        planBadge=str(plan_count["cnt"]) if plan_count and plan_count["cnt"] > 0 else "",
        savedProfile=saved,
    )


@app.put("/api/user/profile")
def save_profile(req: ProfileUpdate, user: dict = Depends(get_current_user)):
    """保存/更新考生信息"""
    uid = user["user_id"]
    existing = fetchone("SELECT user_id FROM user_profiles WHERE user_id = ?", (uid,))

    if existing:
        execute(
            """UPDATE user_profiles
               SET province = ?, score = ?, rank = ?, subjects = ?, preferences = ?, updated_at = CURRENT_TIMESTAMP
               WHERE user_id = ?""",
            (req.province, req.score, req.rank, json.dumps(req.subjects, ensure_ascii=False),
             json.dumps(req.preferences, ensure_ascii=False), uid),
        )
    else:
        execute(
            """INSERT INTO user_profiles (user_id, province, score, rank, subjects, preferences)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (uid, req.province, req.score, req.rank, json.dumps(req.subjects, ensure_ascii=False),
             json.dumps(req.preferences, ensure_ascii=False)),
        )
    logger.info("考生信息已保存 | user=%d province=%s score=%d", uid, req.province, req.score)
    return {"ok": True}


# ═══════════════════════════════════════════════════════════════════════════
#  志愿方案路由
# ═══════════════════════════════════════════════════════════════════════════

@app.post("/api/plan/generate")
def generate_plan(req: GeneratePlanRequest, user: dict | None = Depends(_opt_user)):
    """生成志愿方案。登录用户自动保存到数据库。"""
    province_name = next((p["name"] for p in PROVINCES if p["id"] == req.province), req.province)

    # ── 优先走 LLM ────────────────────────────────────────────────────
    if LLM_ENABLED:
        try:
            logger.info("LLM 模式 | 省份=%s 分数=%d 排名=%d", province_name, req.score, req.rank)
            user_prompt = build_user_prompt(
                province_id=req.province,
                score=req.score,
                rank=req.rank,
                subjects=req.subjects,
                preferences=req.preferences,
            )
            result = chat_json(SYSTEM_PROMPT, user_prompt, temperature=0.7)
            _ensure_plan_structure(result, req)
            logger.info("LLM 方案生成成功")
            _save_plan(user, result)
            return result
        except Exception as e:
            logger.warning("LLM 调用失败，降级为 mock: %s", e)

    # ── Mock 降级 ─────────────────────────────────────────────────────
    logger.info("Mock 模式 | 省份=%s 分数=%d", province_name, req.score)
    result = json.loads(json.dumps(MOCK_PLAN))  # 深拷贝
    result["summary"]["title"] = f"{req.province} {req.score}分 志愿方案"
    result["summary"]["rate"]  = f"排名 {req.rank} · 匹配度 92%"
    _save_plan(user, result)
    return result


def _save_plan(user: dict | None, plan: dict):
    """登录用户自动保存方案到 DB"""
    if user is None:
        return
    execute(
        "INSERT INTO user_plans (user_id, plan_data) VALUES (?, ?)",
        (user["user_id"], json.dumps(plan, ensure_ascii=False)),
    )


def _ensure_plan_structure(data: dict, req: GeneratePlanRequest):
    """补全 LLM 返回的 plan 结构中可能缺失的字段"""
    data.setdefault("shareLabel", "分享")
    summary = data.setdefault("summary", {})
    summary.setdefault("title", f"{req.score}分 志愿方案")
    summary.setdefault("rate",  f"排名 {req.rank}")
    summary.setdefault("stats", [])
    for group in data.setdefault("groups", []):
        group.setdefault("type", "rush")
        group.setdefault("badgeLabel", "20-40%")
        for school in group.get("schools", []):
            detail = school.setdefault("detail", {})
            detail.setdefault("reasons", [])
            detail.setdefault("warning", "")
            detail.setdefault("tuition", "待定")
            detail.setdefault("duration", "四年")
            reasons = detail["reasons"]
            if len(reasons) < 3:
                for _ in range(3 - len(reasons)):
                    reasons.append({"type": "match", "title": "综合评价", "desc": "请咨询学校官网获取最新信息。"})


@app.get("/api/plan/list")
def list_plans(user: dict = Depends(get_current_user)):
    """获取当前用户的历史方案列表"""
    rows = fetchall(
        "SELECT id, plan_data, created_at FROM user_plans WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
        (user["user_id"],),
    )
    plans = []
    for r in rows:
        p = json.loads(r["plan_data"])
        plans.append({
            "id": r["id"],
            "title": p.get("summary", {}).get("title", "方案"),
            "rate": p.get("summary", {}).get("rate", ""),
            "created_at": r["created_at"],
        })
    return {"plans": plans}


@app.delete("/api/plan/{plan_id}")
def delete_plan(plan_id: int, user: dict = Depends(get_current_user)):
    """删除方案"""
    affected = execute(
        "DELETE FROM user_plans WHERE id = ? AND user_id = ?",
        (plan_id, user["user_id"]),
    )
    if not affected:
        from database import _sqlite_write
        # SQLite execute 返回 lastrowid，DELETE 时通过 cursor.rowcount 判断
        pass
    # 检查是否真的删了
    row = fetchone("SELECT id FROM user_plans WHERE id = ? AND user_id = ?", (plan_id, user["user_id"]))
    if row:
        raise HTTPException(404, "方案不存在")
    return {"ok": True}


# ═══════════════════════════════════════════════════════════════════════════
#  省份 & 院校（无需登录）
# ═══════════════════════════════════════════════════════════════════════════

@app.get("/")
def root():
    return {"msg": "智愿 API 运行中", "version": "0.3.0"}


@app.get("/api/provinces")
def get_provinces():
    return {"provinces": PROVINCES}


@app.get("/api/province/{province_id}/exam-config")
def get_exam_config(province_id: str):
    cfg = PROVINCE_EXAM_CONFIG.get(province_id)
    if not cfg:
        cfg = {"mode": "3+1+2", "subjects": ["物理", "历史"]}
    return {
        "provinceId": province_id,
        "autoModeTag": f"自动识别: {cfg['mode']}",
        "score": {"defaultValue": 548, "基准线": 526, "基准线名称": "一本线"},
        "examMode": cfg["mode"],
        "requiredSubjects": cfg["subjects"],
    }


@app.get("/api/schools")
def get_schools(q: str | None = Query(None)):
    if q:
        q_lower = q.lower()
        return {"schools": [s for s in SCHOOLS if q_lower in s["name"].lower()]}
    return {"schools": SCHOOLS}


@app.get("/api/school/{school_id}/admission-history")
def get_admission_history(school_id: str):
    history = ADMISSION_HISTORY.get(school_id)
    if not history:
        raise HTTPException(404, f"院校 {school_id} 的录取数据未找到")
    return history


# ═══════════════════════════════════════════════════════════════════════════
#  静态文件托管
# ═══════════════════════════════════════════════════════════════════════════

from pathlib import Path

# 项目根目录 & 静态文件目录（兼容 Docker 部署）
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_STATIC_DIR   = Path(os.getenv("STATIC_DIR", str(_PROJECT_ROOT))).resolve()

@app.get("/ui/zhiyuan_app.html", tags=["static"])
def serve_html():
    return FileResponse(_STATIC_DIR / "zhiyuan_app.html", media_type="text/html; charset=utf-8")

@app.get("/ui/data.js", tags=["static"])
def serve_data_js():
    return FileResponse(_STATIC_DIR / "data.js", media_type="application/javascript; charset=utf-8")


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
