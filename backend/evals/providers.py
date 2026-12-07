"""Model providers for the eval: the same Sensea prompt and output schema on other companies' models.

Model spec:  provider/model   (no provider = Anthropic)
  anthropic/claude-haiku-5-5   ANTHROPIC_API_KEY
  gemini/gemini-3.5-flash-lite GEMINI_API_KEY      (Google AI Studio)
  openai/gpt-5-mini            OPENAI_API_KEY
  compat/glm-5.3-flash         COMPAT_API_KEY + COMPAT_BASE_URL  (any OpenAI-compatible API:
                               DeepSeek, Zhipu GLM, Groq, OpenRouter, Together, ...)

Only the eval uses this file; the app itself still talks to Claude through app/llm.py.
"""

from __future__ import annotations

import copy
import json
import os
import time

import httpx

TIMEOUT = float(os.getenv("EVAL_TIMEOUT", "90"))


def split_spec(spec: str) -> tuple[str, str]:
    if "/" in spec and spec.split("/", 1)[0] in ("anthropic", "gemini", "openai", "compat"):
        p, m = spec.split("/", 1)
        return p, m
    return "anthropic", spec


def needed_key(spec: str) -> str:
    return {"anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY",
            "compat": "COMPAT_API_KEY"}[split_spec(spec)[0]]


async def call_structured(spec: str, *, system: str | None, tool: dict, content: str, max_tokens: int,
                          effort: str | None = None) -> tuple[dict, dict]:
    """Ask `spec` to fill `tool`'s JSON schema. Returns (arguments, stats with latency/tokens/model)."""
    provider, model = split_spec(spec)
    if provider == "anthropic":
        from app.llm import call_tool

        return await call_tool(model=model, system=system, tool=tool, content=content, max_tokens=max_tokens,
                               effort=effort)
    t0 = time.perf_counter()
    if provider == "gemini":
        args, usage = await _gemini(model, system, tool, content, max_tokens)
    else:
        args, usage = await _openai_compat(provider, model, system, tool, content, max_tokens)
    return args, {"latency_s": round(time.perf_counter() - t0, 2), "model": model, **usage}


# ----------------------------------------------------------------------------- OpenAI-compatible
async def _openai_compat(provider: str, model: str, system: str | None, tool: dict, content: str,
                         max_tokens: int) -> tuple[dict, dict]:
    if provider == "openai":
        base, key = "https://api.openai.com/v1", os.environ["OPENAI_API_KEY"]
    else:
        base, key = os.environ["COMPAT_BASE_URL"].rstrip("/"), os.environ["COMPAT_API_KEY"]
    fn = {"type": "function", "function": {"name": tool["name"], "description": tool.get("description", ""),
                                           "parameters": tool["input_schema"]}}
    body = {
        "model": model,
        "messages": ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": content}],
        "tools": [fn],
        "tool_choice": {"type": "function", "function": {"name": tool["name"]}},
        "max_completion_tokens" if provider == "openai" else "max_tokens": max_tokens * 4,  # reasoning models think first
    }
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        r = await client.post(f"{base}/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"})
        if r.status_code == 400 and "tool_choice" in r.text:  # some APIs only allow "auto"/"required"
            body["tool_choice"] = "required"
            r = await client.post(f"{base}/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"})
        r.raise_for_status()
        data = r.json()
    msg = data["choices"][0]["message"]
    calls = msg.get("tool_calls") or []
    if not calls:
        raise RuntimeError("model did not return a tool call")
    args = calls[0]["function"]["arguments"]
    u = data.get("usage") or {}
    cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0
    return (json.loads(args) if isinstance(args, str) else args), {
        "input_tokens": int(u.get("prompt_tokens", 0)) - int(cached),
        "cache_read_input_tokens": int(cached),
        "output_tokens": int(u.get("completion_tokens", 0)),  # includes reasoning tokens, which are billed
    }


# ----------------------------------------------------------------------------- Gemini
def _gemini_schema(s):
    """JSON Schema -> the OpenAPI subset Gemini's `parameters` accepts (fallback when parametersJsonSchema fails)."""
    if isinstance(s, list):
        return [_gemini_schema(x) for x in s]
    if not isinstance(s, dict):
        return s
    s = copy.deepcopy(s)
    t = s.get("type")
    if isinstance(t, list):
        non_null = [x for x in t if x != "null"]
        s["type"] = non_null[0] if non_null else "string"
        if "null" in t:
            s["nullable"] = True
    for k in ("additionalProperties", "$schema"):
        s.pop(k, None)
    return {k: _gemini_schema(v) for k, v in s.items()}


async def _gemini(model: str, system: str | None, tool: dict, content: str, max_tokens: int) -> tuple[dict, dict]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}

    def body(schema_key: str, schema) -> dict:
        b = {
            "contents": [{"role": "user", "parts": [{"text": content}]}],
            "tools": [{"functionDeclarations": [{"name": tool["name"], "description": tool.get("description", ""),
                                                 schema_key: schema}]}],
            "toolConfig": {"functionCallingConfig": {"mode": "ANY", "allowedFunctionNames": [tool["name"]]}},
            "generationConfig": {"maxOutputTokens": max_tokens * 4},
        }
        if system:
            b["systemInstruction"] = {"parts": [{"text": system}]}
        return b

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        r = await client.post(url, json=body("parametersJsonSchema", tool["input_schema"]), headers=headers)
        if r.status_code == 400:
            r = await client.post(url, json=body("parameters", _gemini_schema(tool["input_schema"])), headers=headers)
        r.raise_for_status()
        data = r.json()
    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    call = next((p["functionCall"] for p in parts if "functionCall" in p), None)
    if call is None:
        raise RuntimeError("model did not return a function call")
    u = data.get("usageMetadata") or {}
    cached = int(u.get("cachedContentTokenCount", 0) or 0)
    return dict(call.get("args") or {}), {
        "input_tokens": int(u.get("promptTokenCount", 0)) - cached,
        "cache_read_input_tokens": cached,
        # thinking tokens are billed as output
        "output_tokens": int(u.get("candidatesTokenCount", 0)) + int(u.get("thoughtsTokenCount", 0) or 0),
    }
