"""
LLM 配置 — 从 backend/.env 文件读取密钥

配置步骤：
  1. 复制  backend/.env.example 为 backend/.env
  2. 在  backend/.env 中填入真实 API Key
  3. 重启后端即可生效

支持的 LLM：
  - GLM（智谱 · 推荐：免费、中文强）→  ZHIPU_API_KEY
  - DeepSeek（便宜、中文强）            →  DEEPSEEK_API_KEY
  - Groq（免费、快速）                   →  GROQ_API_KEY
  - OpenAI（稳定但贵）                   →  OPENAI_API_KEY
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# 读取同目录下的 .env 文件（backend/.env）
_env_path = Path(__file__).parent / ".env"
if _env_path.exists():
    load_dotenv(dotenv_path=_env_path)
    print(f"[config] 已加载密钥文件：{_env_path}")
else:
    print(f"[config] 警告：未找到 {_env_path}，将仅从环境变量读取")

# ── 通用 OpenAI 兼容配置 ──────────────────────────────────────────────────
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "zhipu")  # zhipu | deepseek | groq | openai

PROVIDER_CONFIG = {
    "zhipu": {
        "api_key":   os.getenv("ZHIPU_API_KEY", ""),
        "base_url":  "https://open.bigmodel.cn/api/paas/v4/",
        "model":     "glm-4-flash",           # 免费模型
        "max_tokens": 4096,
    },
    "deepseek": {
        "api_key":   os.getenv("DEEPSEEK_API_KEY", ""),
        "base_url":  "https://api.deepseek.com",
        "model":     "deepseek-chat",
        "max_tokens": 4096,
    },
    "groq": {
        "api_key":   os.getenv("GROQ_API_KEY", ""),
        "base_url":  "https://api.groq.com/openai/v1",
        "model":     "llama-3.3-70b-versatile",
        "max_tokens": 4096,
    },
    "openai": {
        "api_key":   os.getenv("OPENAI_API_KEY", ""),
        "base_url":  "https://api.openai.com/v1",
        "model":     "gpt-4o-mini",
        "max_tokens": 4096,
    },
}

# ── 运行时参数 ────────────────────────────────────────────────────────────
cfg = PROVIDER_CONFIG.get(LLM_PROVIDER, PROVIDER_CONFIG["zhipu"])

API_KEY    = cfg["api_key"]
BASE_URL   = cfg["base_url"]
MODEL      = cfg["model"]
MAX_TOKENS = cfg["max_tokens"]

# 是否启用 LLM（没有 API Key 时自动降级为 mock）
LLM_ENABLED = bool(API_KEY)

if not LLM_ENABLED:
    print(
        "\n[config] ⚠️  未配置 API Key，LLM 功能已禁用（将使用 mock 数据）\n"
        "          请编辑  backend/.env  填入 ZHIPU_API_KEY 后重启服务。\n"
        "          注册：https://open.bigmodel.cn  →  API Keys\n"
        "          参考：backend/.env.example\n"
    )
else:
    print(f"[config] ✅ LLM 已启用 | provider={LLM_PROVIDER} | model={MODEL}")
