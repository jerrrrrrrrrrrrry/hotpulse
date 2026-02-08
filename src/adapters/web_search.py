from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlencode, urlparse, unquote

from src.adapters.base import BaseAdapter
from src.models import HotItem


class WebSearchAdapter(BaseAdapter):
    SEARCH_URL = "https://html.duckduckgo.com/html/"
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

    @property
    def name(self) -> str:
        return "web_search"

    async def _fetch_query(self, query: str) -> list[HotItem]:
        params = urlencode({"q": query})
        url = f"{self.SEARCH_URL}?{params}"
        try:
            response = await self.client.get(url, headers={"User-Agent": self.USER_AGENT})
            response.raise_for_status()
        except Exception as exc:
            print(f"[web_search] failed to fetch query '{query}': {exc}")
            return []

        return self._parse_results(response.text)

    def _parse_results(self, html_text: str) -> list[HotItem]:
        result_blocks = re.findall(
            r'<div\b[^>]*class="[^"]*\bresult\b[^"]*"[^>]*>(.*?)</div>\s*</div>',
            html_text,
            flags=re.DOTALL | re.IGNORECASE,
        )

        if not result_blocks:
            result_blocks = re.findall(
                r'<div\b[^>]*class="[^"]*\bresult\b[^"]*"[^>]*>(.*?)</div>',
                html_text,
                flags=re.DOTALL | re.IGNORECASE,
            )

        now = datetime.now(timezone.utc).isoformat()
        items: list[HotItem] = []
        for block in result_blocks:
            link_match = re.search(
                r'<a\b[^>]*class="[^"]*\bresult__a\b[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                block,
                flags=re.DOTALL | re.IGNORECASE,
            )
            if not link_match:
                continue

            raw_url = link_match.group(1)
            title = self._clean_text(link_match.group(2))
            if not title:
                continue

            snippet_match = re.search(
                r'<a\b[^>]*class="[^"]*\bresult__snippet\b[^"]*"[^>]*>(.*?)</a>',
                block,
                flags=re.DOTALL | re.IGNORECASE,
            )
            summary = self._clean_text(snippet_match.group(1)) if snippet_match else ""

            items.append(
                HotItem(
                    title=title,
                    url=self._extract_real_url(raw_url),
                    source="web_search",
                    timestamp=now,
                    summary=summary,
                )
            )

            if len(items) >= 10:
                break

        return items

    def _extract_real_url(self, url: str) -> str:
        parsed = urlparse(url)
        query_params = parse_qs(parsed.query)

        uddg_values = query_params.get("uddg", [])
        if uddg_values:
            return unquote(uddg_values[0])

        if parsed.path.startswith("/l/") and query_params.get("uddg"):
            return unquote(query_params["uddg"][0])

        return html.unescape(url)

    def _clean_text(self, value: str) -> str:
        without_tags = re.sub(r"<[^>]+>", " ", value)
        return re.sub(r"\s+", " ", html.unescape(without_tags)).strip()

    async def fetch(self) -> list[HotItem]:
        queries = getattr(self.config, "queries", []) or []
        items: list[HotItem] = []

        for query in queries:
            clean_query = str(query).strip()
            if not clean_query:
                continue
            items.extend(await self._fetch_query(clean_query))

        return items
