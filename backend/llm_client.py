"""
通用 LLM 客户端 — OpenAI 兼容接口。
支持 Groq / DeepSeek / OpenAI 等所有兼容服务。
"""

import json
import logging
from openai import OpenAI

from config import API_KEY, BASE_URL, MODEL, MAX_TOKENS, LLM_ENABLED

logger = logging.getLogger("llm")

_client = OpenAI(api_key=API_KEY, base_url=BASE_URL) if LLM_ENABLED else None


def chat_json(
    system_prompt: str,
    user_prompt:   str,
    temperature:   float = 0.7,
) -> dict:
    """
    发送对话请求，要求 LLM 返回纯 JSON。

    成功 → 返回解析后的 dict
    失败 → 抛出 RuntimeError
    """
    import time

    if not LLM_ENABLED or _client is None:
        raise RuntimeError("LLM 未配置 API Key，请在 .env 中设置 ZHIPU_API_KEY")

    start = time.time()
    logger.info("→ 调用 %s / %s", BASE_URL, MODEL)

    try:
        response = _client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system",  "content": system_prompt},
                {"role": "user",    "content": user_prompt},
            ],
            temperature=temperature,
            max_tokens=MAX_TOKENS,
            response_format={"type": "json_object"},
        )
    except Exception as e:
        dur = (time.time() - start) * 1000
        logger.error("← LLM 调用失败 (%.1fms): %s", dur, e)
        raise

    dur = (time.time() - start) * 1000
    raw = response.choices[0].message.content
    usage = getattr(response, "usage", None)

    if usage:
        logger.info(
            "← LLM 返回 | %.1fms | prompt=%d completion=%d total=%d | %d 字符",
            dur,
            usage.prompt_tokens,
            usage.completion_tokens,
            usage.total_tokens,
            len(raw) if raw else 0,
        )
    else:
        logger.info("← LLM 返回 | %.1fms | %d 字符", dur, len(raw) if raw else 0)

    if not raw:
        raise RuntimeError("LLM 返回了空响应")

    # 清理可能的 markdown 代码块包裹
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0]

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        logger.error("JSON 解析失败: %s\n原始返回(前500字): %s", e, raw[:500])
        raise RuntimeError(f"LLM 返回的不是合法 JSON: {e}")
