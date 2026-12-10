"""DeepSeek（OpenAI 兼容）模型客户端。"""
import json
import re
from typing import AsyncIterator

import httpx

from ..config import settings


class LLMError(Exception):
    pass


def is_configured() -> bool:
    return bool(settings.deepseek_api_key)


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }


def _endpoint() -> str:
    return settings.deepseek_base_url.rstrip("/") + "/chat/completions"


def _strip_fence(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


async def complete_json(system: str, user: str, temperature: float = 0.1) -> dict | None:
    """请求模型返回 JSON。失败返回 None（调用方走降级逻辑）。"""
    if not is_configured():
        return None
    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "stream": False,
    }
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            resp = await client.post(_endpoint(), headers=_headers(), json=payload)
            if resp.status_code >= 400:
                # 某些模型不支持 response_format，降级重试一次
                payload.pop("response_format", None)
                resp = await client.post(_endpoint(), headers=_headers(), json=payload)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return json.loads(_strip_fence(content))
    except Exception:
        return None


async def stream_chat(messages: list[dict], temperature: float = 0.3) -> AsyncIterator[str]:
    """流式对话，逐段产出文本。"""
    if not is_configured():
        raise LLMError("模型未配置")
    payload = {
        "model": settings.deepseek_model,
        "messages": messages,
        "temperature": temperature,
        "stream": True,
    }
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", _endpoint(), headers=_headers(), json=payload) as resp:
                if resp.status_code >= 400:
                    body = (await resp.aread()).decode("utf-8", "ignore")[:300]
                    raise LLMError(f"模型接口错误 {resp.status_code}: {body}")
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        delta = chunk["choices"][0]["delta"].get("content")
                        if delta:
                            yield delta
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
    except LLMError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise LLMError(str(exc)) from exc
