from __future__ import annotations

from datetime import datetime, timezone

import httpx

from src.adapters.base import BaseAdapter
from src.models import HotItem


class RedditAdapter(BaseAdapter):
    API_URL_TEMPLATE = "https://www.reddit.com/r/{subreddit}/hot.json?limit=10"
    USER_AGENT = "HotPulse/1.0 (hot topic aggregator)"

    @property
    def name(self) -> str:
        return "reddit"

    async def _fetch_subreddit(self, subreddit: str) -> list[HotItem]:
        url = self.API_URL_TEMPLATE.format(subreddit=subreddit)
        try:
            response = await self.client.get(url, headers={"User-Agent": self.USER_AGENT})
            if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
                print(f"[reddit] rate limited for r/{subreddit}; skipping")
                return []
            response.raise_for_status()
        except Exception as exc:
            print(f"[reddit] failed to fetch r/{subreddit}: {exc}")
            return []

        try:
            payload = response.json()
            children = payload.get("data", {}).get("children", [])
        except Exception as exc:
            print(f"[reddit] invalid response for r/{subreddit}: {exc}")
            return []

        items: list[HotItem] = []
        for child in children:
            post = child.get("data", {})
            title = str(post.get("title") or "")
            if not title:
                continue

            created_utc = float(post.get("created_utc") or 0)
            timestamp = datetime.fromtimestamp(created_utc, tz=timezone.utc).isoformat()

            post_url = str(post.get("url") or "").strip()
            is_self_post = bool(post.get("is_self", False))
            permalink = str(post.get("permalink") or "").strip()
            if post_url and not is_self_post:
                resolved_url = post_url
            else:
                resolved_url = f"https://www.reddit.com{permalink}" if permalink else ""

            selftext = str(post.get("selftext") or "")
            score = int(post.get("score") or post.get("ups") or 0)

            items.append(
                HotItem(
                    title=title,
                    url=resolved_url,
                    source="reddit",
                    timestamp=timestamp,
                    summary=selftext[:200],
                    score=score,
                )
            )

        return items

    async def fetch(self) -> list[HotItem]:
        subreddits = getattr(self.config, "subreddits", []) or []
        items: list[HotItem] = []

        for subreddit in subreddits:
            clean_name = str(subreddit).strip()
            if not clean_name:
                continue
            items.extend(await self._fetch_subreddit(clean_name))

        return items
