import logging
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

    def _get_model_config(self, model_id: str) -> LLMModelConfig | None:
        for m in self.config.models:
            if m.id == model_id:
                return m
        return None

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
                event_hooks={"request": [_strip_authorization]}
            )
            client = AsyncAnthropic(
                base_url=model_config.base_url,
                api_key=model_config.api_key or "sk-placeholder",
                http_client=http_client,
            )
        else:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(
                base_url=model_config.base_url,
                api_key=model_config.api_key or "sk-placeholder",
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
        return [{"id": m.id, "name": m.name} for m in self.config.models if m.api_key]
