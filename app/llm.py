"""Minimal DeepSeek / OpenAI-compatible chat client (standard library only)."""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from typing import Any

from . import config


class LLMError(RuntimeError):
    def __init__(self, message: str, *, status: int | None = None, detail: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.detail = detail


def _endpoint() -> str:
    base = config.DEEPSEEK_BASE_URL.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def is_configured() -> bool:
    return bool(config.DEEPSEEK_API_KEY) or config.LLM_MOCK


def _friendly_http_error(status: int, body: str) -> LLMError:
    detail = body[:800]
    if status == 401:
        return LLMError("DeepSeek API Key 无效或未授权，请检查 .env 中的 DEEPSEEK_API_KEY。", status=status, detail=detail)
    if status == 402:
        return LLMError("DeepSeek 账户余额不足，请充值后再试。", status=status, detail=detail)
    if status == 429:
        return LLMError("DeepSeek 请求过于频繁或额度受限，请稍后重试。", status=status, detail=detail)
    if status == 400:
        return LLMError("DeepSeek 请求参数有误（可能是模型名或 JSON 模式不兼容）。", status=status, detail=detail)
    if status >= 500:
        return LLMError("DeepSeek 服务端暂时不可用，请稍后重试。", status=status, detail=detail)
    return LLMError(f"DeepSeek API 调用失败（HTTP {status}）。", status=status, detail=detail)


def chat(
    messages: list[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
    timeout: float | None = None,
    json_mode: bool | None = None,
    retries: int = 2,
) -> dict[str, Any]:
    """Call the chat completions endpoint and return content and usage."""
    if not config.DEEPSEEK_API_KEY:
        raise LLMError("未配置 DEEPSEEK_API_KEY。请将 DeepSeek API Key 写入项目根目录 .env 文件。")

    payload: dict[str, Any] = {
        "model": config.DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
        "max_tokens": config.LLM_MAX_TOKENS if max_tokens is None else max_tokens,
        "stream": False,
    }
    use_json = config.LLM_JSON_MODE if json_mode is None else json_mode
    if use_json:
        payload["response_format"] = {"type": "json_object"}

    headers = {
        "Authorization": f"Bearer {config.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "cpp-code-doctor/1.0",
    }
    url = _endpoint()
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout or config.LLM_TIMEOUT) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            latency_ms = int((time.perf_counter() - started) * 1000)
            data = json.loads(raw)
            choices = data.get("choices") or []
            if not choices:
                raise LLMError("DeepSeek 返回内容为空。", detail=raw[:500])
            content = ((choices[0].get("message") or {}).get("content") or "").strip()
            usage = data.get("usage") or {}
            return {
                "content": content,
                "model": data.get("model") or config.DEEPSEEK_MODEL,
                "usage": {
                    "input": int(usage.get("prompt_tokens", 0) or 0),
                    "output": int(usage.get("completion_tokens", 0) or 0),
                    "total": int(usage.get("total_tokens", 0) or 0),
                    "cache_hit": int(usage.get("prompt_cache_hit_tokens", 0) or 0),
                },
                "latency_ms": latency_ms,
                "raw": data,
            }
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            # Some OpenAI-compatible endpoints do not support response_format.
            if exc.code == 400 and payload.get("response_format") and attempt == 0:
                payload.pop("response_format", None)
                continue
            if exc.code in {429, 500, 502, 503, 504} and attempt < retries:
                last_error = _friendly_http_error(exc.code, err_body)
                time.sleep(2 + attempt * 2)
                continue
            raise _friendly_http_error(exc.code, err_body) from exc
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as exc:
            last_error = LLMError(f"无法连接 DeepSeek API：{exc}")
            if attempt < retries:
                time.sleep(2 + attempt * 2)
                continue
            raise last_error from exc
        except json.JSONDecodeError as exc:
            raise LLMError("DeepSeek 返回了无法解析的响应。", detail=str(exc)) from exc
    if last_error:
        raise last_error
    raise LLMError("DeepSeek API 调用失败。")
