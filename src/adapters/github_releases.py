from __future__ import annotations

import asyncio
import re

from src.models import HotItem

try:
    from src.adapters.base import BaseAdapter
except ModuleNotFoundError:  # pragma: no cover - compatibility fallback
    class BaseAdapter:  # type: ignore[too-many-ancestors]
        def __init__(self, config, http_client):
            self.config = config
            self.client = http_client


class GitHubReleasesAdapter(BaseAdapter):
    API_BASE_URL = "https://api.github.com/repos"

    @property
    def name(self) -> str:
        return "github_releases"

    async def fetch(self) -> list[HotItem]:
        repos = [str(repo).strip() for repo in getattr(self.config, "repos", []) if str(repo).strip()]
        if not repos:
            return []

        tasks = [self._fetch_repo_release(repo) for repo in repos]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        items: list[HotItem] = []
        for result in results:
            if isinstance(result, HotItem):
                items.append(result)
        return items

    async def _fetch_repo_release(self, repo: str) -> HotItem | None:
        if repo.count("/") != 1:
            return None

        owner, name = repo.split("/", maxsplit=1)
        if not owner or not name:
            return None

        url = f"{self.API_BASE_URL}/{owner}/{name}/releases/latest"

        try:
            response = await self.client.get(
                url,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "HotPulse/1.0",
                },
            )
            if response.status_code == 404:
                return None
            response.raise_for_status()
            payload = response.json()
        except Exception:
            return None

        try:
            tag_name = str(payload.get("tag_name", "")).strip()
            html_url = str(payload.get("html_url", "")).strip()
            published_at = str(payload.get("published_at", "")).strip()
            body = str(payload.get("body", ""))

            if not html_url:
                return None

            summary = self._strip_markdown(body)
            if len(summary) > 300:
                summary = summary[:300].rstrip()

            title = f"{owner}/{name} {tag_name}".strip()

            return HotItem(
                title=title,
                url=html_url,
                source=self.name,
                timestamp=published_at,
                summary=summary,
                release_notes=body,
            )
        except Exception:
            return None

    def _strip_markdown(self, text: str) -> str:
        cleaned = text
        cleaned = re.sub(r"```[\s\S]*?```", " ", cleaned)
        cleaned = re.sub(r"`([^`]*)`", r"\1", cleaned)
        cleaned = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", cleaned)
        cleaned = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", cleaned)
        cleaned = re.sub(r"^\s{0,3}#{1,6}\s*", "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r"[*_~>-]", " ", cleaned)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned
