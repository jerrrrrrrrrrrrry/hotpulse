import logging
import asyncio
import json
import os
import shutil
from pathlib import Path
from typing import Any, cast

import httpx

from src.config import AIConfig, LLMModelConfig

logger = logging.getLogger(__name__)


async def _strip_authorization(request: httpx.Request):
    """移除 Authorization 头，防止 Anthropic SDK 自动注入的 env var token 干扰代理认证。"""
    if "authorization" in request.headers:
        del request.headers["authorization"]


class LLMClient:
    def __init__(self, config: AIConfig):
        self.config = config
        self._clients: dict[str, Any] = {}

    @staticmethod
    def _use_env_proxy() -> bool:
        flag = os.getenv("HOTPULSE_TRUST_ENV", "false").strip().lower()
        return flag in {"1", "true", "yes", "on"}

    def _get_model_config(self, model_id: str) -> LLMModelConfig | None:
        for m in self.config.models:
            if m.id == model_id:
                return m
        return None

    @staticmethod
    def _normalize_auth_file_path(path_str: str) -> Path | None:
        p = (path_str or "").strip()
        if not p:
            return None

        # Windows path -> WSL path (C:\Users\... => /mnt/c/Users/...)
        if len(p) >= 3 and p[1] == ":" and p[2] in {"\\", "/"}:
            drive = p[0].lower()
            rest = p[2:].replace("\\", "/").lstrip("/")
            return Path(f"/mnt/{drive}/{rest}")

        return Path(p).expanduser()

    def _resolve_openai_api_key(self, model_config: LLMModelConfig) -> str:
        # Prefer auth.json when configured (OpenCode style)
        if model_config.auth_file:
            path = self._normalize_auth_file_path(model_config.auth_file)
            if path and path.exists():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    provider = model_config.auth_provider or "openai"
                    entry = data.get(provider, {}) if isinstance(data, dict) else {}
                    if isinstance(entry, dict):
                        token = str(entry.get("access") or entry.get("key") or "").strip()
                        if token:
                            return token
                except Exception as e:
                    logger.warning(f"读取 auth_file 失败 [{model_config.id}]: {e}")
            else:
                logger.warning(f"auth_file 不存在 [{model_config.id}]: {model_config.auth_file}")

        return (model_config.api_key or "").strip()

    def has_credentials(self, model_id: str) -> bool:
        mc = self._get_model_config(model_id)
        if not mc:
            return False
        if mc.api_type == "openai":
            return bool(self._resolve_openai_api_key(mc))
        return bool(mc.api_key)

    async def _openai_via_opencode(self, model_config: LLMModelConfig, system_prompt: str, user_message: str) -> str:
        """Use OpenCode CLI path (auth.json/OAuth flow) for OpenAI models."""
        opencode_bin = shutil.which("opencode")
        if not opencode_bin:
            raise RuntimeError("opencode command not found")

        model = model_config.model
        provider_model = model if "/" in model else f"openai/{model}"
        prompt = f"{system_prompt}\n\n{user_message}"

        proc = await asyncio.create_subprocess_exec(
            opencode_bin,
            "run",
            "-m",
            provider_model,
            "--format",
            "json",
            prompt,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(stderr.decode("utf-8", errors="ignore").strip() or f"opencode exit {proc.returncode}")

        text_parts: list[str] = []
        for line in stdout.decode("utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except Exception:
                continue
            if evt.get("type") == "text":
                part = evt.get("part", {})
                if isinstance(part, dict):
                    t = str(part.get("text", "")).strip()
                    if t:
                        text_parts.append(t)

        merged = "\n".join(text_parts).strip()
        if not merged:
            raise RuntimeError("opencode returned empty text")
        return merged

    def _get_client(self, model_config: LLMModelConfig) -> Any:
        """Lazy-init client for a model, cached."""
        mid = model_config.id
        if mid in self._clients:
            return self._clients[mid]

        if model_config.api_type == "anthropic":
            from anthropic import AsyncAnthropic

            # 使用 event_hooks 移除 SDK 自动注入的 Authorization 头
            # 避免环境变量 ANTHROPIC_AUTH_TOKEN 干扰代理认证
            http_client = httpx.AsyncClient(
                event_hooks={"request": [_strip_authorization]},
                trust_env=self._use_env_proxy(),
            )
            client = AsyncAnthropic(
                base_url=model_config.base_url,
                api_key=model_config.api_key or "sk-placeholder",
                http_client=http_client,
            )
        else:
            from openai import AsyncOpenAI

            http_client = httpx.AsyncClient(
                trust_env=self._use_env_proxy(),
            )
            api_key = self._resolve_openai_api_key(model_config)

            client = AsyncOpenAI(
                base_url=model_config.base_url,
                api_key=api_key or "sk-placeholder",
                http_client=http_client,
            )
        self._clients[mid] = client
        return client

    async def call(self, model_id: str, system_prompt: str, user_message: str, max_tokens: int = 1000) -> str:
        model_config = self._get_model_config(model_id)
        if not model_config:
            return ""

        client = cast(Any, self._get_client(model_config))
        if model_config.api_type == "anthropic":
            response = await client.messages.create(
                model=model_config.model,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}],
                max_tokens=max_tokens,
            )
            if response.content:
                first = cast(Any, response.content[0])
                return cast(str, getattr(first, "text", ""))
            return ""

        # OpenCode-style auth flow: if auth_file configured, prefer delegating to opencode CLI.
        # This matches user's expectation of using auth.json instead of direct API key path.
        if model_config.auth_file:
            try:
                return await self._openai_via_opencode(model_config, system_prompt, user_message)
            except Exception as e:
                logger.warning(f"OpenCode auth path failed [{model_config.id}], fallback to direct OpenAI API: {e}")

        return await self._openai_chat_call(
            client=client,
            model_config=model_config,
            system_prompt=system_prompt,
            user_message=user_message,
            max_tokens=max_tokens,
        )

    async def _openai_chat_call(self, client: Any, model_config: LLMModelConfig, system_prompt: str, user_message: str, max_tokens: int) -> str:
        api_key = self._resolve_openai_api_key(model_config)
        if not api_key:
            return ""

        # Update client key when access token rotates
        if getattr(client, "api_key", None) != api_key:
            client.api_key = api_key

        response = await client.chat.completions.create(
            model=model_config.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            max_tokens=max_tokens,
        )
        return response.choices[0].message.content or ""

    def get_available_models(self) -> list[dict[str, str]]:
        available: list[dict[str, str]] = []
        for m in self.config.models:
            if m.api_type == "openai":
                if self._resolve_openai_api_key(m):
                    available.append({"id": m.id, "name": m.name})
            elif m.api_key:
                available.append({"id": m.id, "name": m.name})
        return available
