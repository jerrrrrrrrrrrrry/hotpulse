from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from src.adapters.base import BaseAdapter
from src.models import HotItem


class HackerNewsAdapter(BaseAdapter):
    API_BASE = "https://hacker-news.firebaseio.com/v0/"

    @property
    def name(self) -> str:
        return "hackernews"

    async def _fetch_story(self, story_id: int) -> dict[str, object] | None:
        try:
            response = await self.client.get(f"{self.API_BASE}item/{story_id}.json")
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            print(f"[hackernews] failed to fetch story {story_id}: {exc}")
            return None

    def _matches_keywords(self, title: str) -> bool:
        keywords = getattr(self.config, "keywords", []) or []
        if not keywords:
            return True
        lowered_title = title.lower()
        return any(str(keyword).lower() in lowered_title for keyword in keywords)

    def _matches_score(self, score: int) -> bool:
        min_score = int(getattr(self.config, "min_score", 0) or 0)
        if min_score == 0:
            return True
        return score >= min_score

    @staticmethod
    def _to_int(value: object, default: int = 0) -> int:
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return int(value)
        if isinstance(value, str):
            try:
                return int(value)
            except ValueError:
                return default
        return default

    async def fetch(self) -> list[HotItem]:
        try:
            response = await self.client.get(f"{self.API_BASE}topstories.json")
            response.raise_for_status()
            story_ids = response.json()[:30]
        except Exception as exc:
            print(f"[hackernews] failed to fetch top stories: {exc}")
            return []

        tasks = [self._fetch_story(story_id) for story_id in story_ids]
        stories = await asyncio.gather(*tasks)

        items: list[HotItem] = []
        for story in stories:
            if not story:
                continue

            title = str(story.get("title") or "")
            score = self._to_int(story.get("score"), 0)

            if not self._matches_keywords(title):
                continue
            if not self._matches_score(score):
                continue

            story_id = story.get("id")
            url = story.get("url") or f"https://news.ycombinator.com/item?id={story_id}"
            timestamp = datetime.fromtimestamp(self._to_int(story.get("time"), 0), tz=timezone.utc).isoformat()

            items.append(
                HotItem(
                    title=title,
                    url=str(url),
                    source="hackernews",
                    timestamp=timestamp,
                    summary=title[:200],
                    score=score,
                )
            )

        return items
