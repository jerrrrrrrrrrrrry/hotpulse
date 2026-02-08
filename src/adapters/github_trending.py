from __future__ import annotations

import asyncio
import html
import random
import re
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from src.models import HotItem

if TYPE_CHECKING:
    from src.adapters.base import BaseAdapter
else:
    try:
        from src.adapters.base import BaseAdapter
    except ModuleNotFoundError:  # pragma: no cover - compatibility fallback
        class BaseAdapter:  # type: ignore[too-many-ancestors]
            def __init__(self, config, http_client):
                self.config = config
                self.client = http_client


class GitHubTrendingAdapter(BaseAdapter):
    BASE_URL = "https://github.com/trending"

    @property
    def name(self) -> str:
        return "github_trending"

    async def fetch(self) -> list[HotItem]:
        since_values = getattr(self.config, "since", ["daily"])
        if isinstance(since_values, str):
            since_values = [since_values]

        languages = [str(lang).strip().lower() for lang in getattr(self.config, "languages", []) if str(lang).strip()]

        semaphore = asyncio.Semaphore(2)

        async def throttled_fetch(url: str, dimension: str) -> list[HotItem]:
            async with semaphore:
                await asyncio.sleep(random.uniform(0.5, 1.0))
                items = await self._fetch_page(url)
                for item in items:
                    item.dimension = dimension
                return items

        tasks = []
        for dimension in since_values:
            if languages:
                for language in languages:
                    url = f"{self.BASE_URL}/{language}?since={dimension}"
                    tasks.append(throttled_fetch(url, dimension))
            else:
                url = f"{self.BASE_URL}?since={dimension}"
                tasks.append(throttled_fetch(url, dimension))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        dimension_items: dict[str, list[HotItem]] = {}
        seen_urls: dict[str, set[str]] = {}
        all_items: list[HotItem] = []

        for result in results:
            if not isinstance(result, list):
                continue
            for item in result:
                dim = item.dimension
                if dim not in dimension_items:
                    dimension_items[dim] = []
                    seen_urls[dim] = set()
                if item.url not in seen_urls[dim]:
                    seen_urls[dim].add(item.url)
                    dimension_items[dim].append(item)

        for dimension in since_values:
            items = dimension_items.get(dimension, [])
            items.sort(key=lambda x: (x.stars or 0), reverse=True)
            all_items.extend(items[:10])

        return all_items

    async def _fetch_page(self, url: str) -> list[HotItem]:
        try:
            response = await self.client.get(
                url,
                headers={"User-Agent": "HotPulse/1.0"},
                follow_redirects=True,
            )
            response.raise_for_status()
        except Exception:
            return []

        return self._parse_trending_html(response.text)

    def _parse_trending_html(self, html_text: str) -> list[HotItem]:
        now = datetime.now(timezone.utc).isoformat()
        items: list[HotItem] = []

        for article in re.findall(
            r"<article\b[^>]*class=\"[^\"]*\bBox-row\b[^\"]*\"[^>]*>(.*?)</article>",
            html_text,
            flags=re.DOTALL | re.IGNORECASE,
        ):
            try:
                href_match = re.search(r"<h2\b[^>]*>.*?<a\b[^>]*href=\"([^\"]+)\"", article, flags=re.DOTALL | re.IGNORECASE)
                if not href_match:
                    continue

                repo_path = href_match.group(1).strip()
                if not repo_path.startswith("/"):
                    repo_path = f"/{repo_path}"

                full_url = f"https://github.com{repo_path}"
                title = repo_path.strip("/")
                if not title:
                    continue

                description = ""
                description_match = re.search(r"<p\b[^>]*>(.*?)</p>", article, flags=re.DOTALL | re.IGNORECASE)
                if description_match:
                    description = self._clean_text(description_match.group(1))

                language = None
                language_match = re.search(
                    r"<span\b[^>]*itemprop=\"programmingLanguage\"[^>]*>(.*?)</span>",
                    article,
                    flags=re.DOTALL | re.IGNORECASE,
                )
                if language_match:
                    language_text = self._clean_text(language_match.group(1))
                    language = language_text or None

                stars = None
                stars_match = re.search(r"([\d,]+)\s+stars?\s+today", article, flags=re.IGNORECASE)
                if stars_match:
                    stars = self._parse_int(stars_match.group(1))

                items.append(
                    HotItem(
                        title=title,
                        url=full_url,
                        source=self.name,
                        timestamp=now,
                        summary=description,
                        stars=stars,
                        language=language,
                    )
                )
            except Exception:
                continue

        return items

    def _clean_text(self, value: str) -> str:
        without_tags = re.sub(r"<[^>]+>", " ", value)
        normalized = re.sub(r"\s+", " ", html.unescape(without_tags)).strip()
        return normalized

    def _parse_int(self, value: str) -> int | None:
        try:
            return int(value.replace(",", ""))
        except (TypeError, ValueError):
            return None
