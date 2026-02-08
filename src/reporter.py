from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from src.config import ReportConfig
from src.models import HotItem, Report


class Reporter:
    def __init__(self, config: ReportConfig):
        self.config = config
        self.output_dir = Path(config.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save(self, report: Report) -> tuple[str, str]:
        report_dt = self._parse_timestamp(report.timestamp)
        day_part = report_dt.strftime("%Y-%m-%d")
        time_file = report_dt.strftime("%H-%M")

        day_dir = self.output_dir / day_part
        day_dir.mkdir(parents=True, exist_ok=True)

        json_path = day_dir / f"{time_file}.json"
        md_path = day_dir / f"{time_file}.md"

        json_path.write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        md_path.write_text(self._render_markdown(report, report_dt), encoding="utf-8")

        return str(json_path), str(md_path)

    def list_reports(self) -> list[dict]:
        if not self.output_dir.exists():
            return []

        reports: list[dict] = []
        for day_dir in self.output_dir.iterdir():
            if not day_dir.is_dir():
                continue
            try:
                datetime.strptime(day_dir.name, "%Y-%m-%d")
            except ValueError:
                continue

            for json_file in day_dir.glob("*.json"):
                time_part = json_file.stem
                reports.append(
                    {
                        "date": day_dir.name,
                        "time": time_part,
                        "json_path": str(json_file),
                        "md_path": str(day_dir / f"{time_part}.md"),
                    }
                )

        reports.sort(key=lambda item: (item["date"], item["time"]), reverse=True)
        return reports

    def load_report(self, json_path: str) -> Report:
        data = json.loads(Path(json_path).read_text(encoding="utf-8"))
        return Report.from_dict(data)

    def cleanup_old(self):
        if self.config.keep_days == 0:
            return

        today = datetime.now().date()
        threshold = today - timedelta(days=self.config.keep_days)

        if not self.output_dir.exists():
            return

        for day_dir in self.output_dir.iterdir():
            if not day_dir.is_dir():
                continue
            try:
                day_date = datetime.strptime(day_dir.name, "%Y-%m-%d").date()
            except ValueError:
                continue
            if day_date < threshold:
                shutil.rmtree(day_dir)

    @staticmethod
    def _parse_timestamp(value: str) -> datetime:
        cleaned = (value or "").strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        if cleaned:
            try:
                return datetime.fromisoformat(cleaned)
            except ValueError:
                pass
        return datetime.now()

    def _render_markdown(self, report: Report, report_dt: datetime) -> str:
        date_part = report_dt.strftime("%Y-%m-%d")
        time_part = report_dt.strftime("%H:%M")

        source_items: dict[str, list[HotItem]] = {}
        for result in report.results:
            items = result.items or []
            if not items:
                continue
            source_key = self._normalize_source(result.source)
            source_items.setdefault(source_key, []).extend(items)

        total_items = sum(len(items) for items in source_items.values())
        source_count = len(source_items)

        lines = [
            f"# 热点日报 — {date_part} {time_part}",
            "",
            f"> 共抓取 {total_items} 条热点信息，来自 {source_count} 个数据源",
            "",
            "---",
            "",
        ]

        lines.extend(self._render_github_trending(source_items.get("github_trending", [])))
        lines.extend(self._render_github_releases(source_items.get("github_releases", [])))
        lines.extend(self._render_hackernews(source_items.get("hackernews", [])))
        lines.extend(self._render_reddit(source_items.get("reddit", [])))
        lines.extend(self._render_web_search(source_items.get("web_search", [])))

        return "\n".join(lines).strip() + "\n"

    def _render_github_trending(self, items: list[HotItem]) -> list[str]:
        if not items:
            return []

        lines = [
            "## 📊 GitHub Trending",
            "",
            "| 项目 | 语言 | 今日Star | 描述 |",
            "|------|------|---------|------|",
        ]
        for item in items:
            name = self._escape_table(item.title or "(untitled)")
            url = item.url or "#"
            language = self._escape_table(item.language or "-")
            stars = f"⭐+{item.stars}" if item.stars is not None else "-"
            summary = self._escape_table(item.summary or "-")
            lines.append(f"| [{name}]({url}) | {language} | {stars} | {summary} |")
            lines.extend(self._render_ai_comments(item))
            lines.extend(self._render_translations(item))

        lines.append("")
        return lines

    def _render_github_releases(self, items: list[HotItem]) -> list[str]:
        if not items:
            return []

        lines = ["## 🆕 版本更新 (GitHub Releases)", ""]
        for item in items:
            title = item.title or "(untitled)"
            url = item.url or "#"
            summary = item.summary or ""
            tail = f" — {summary}" if summary else ""
            lines.append(f"- **[{title}]({url})**{tail}")
            lines.extend(self._render_ai_comments(item, indent="  "))
            lines.extend(self._render_translations(item, indent="  "))

        lines.append("")
        return lines

    def _render_hackernews(self, items: list[HotItem]) -> list[str]:
        if not items:
            return []

        lines = ["## 🔥 Hacker News 热门", ""]
        for idx, item in enumerate(items, 1):
            points = item.score if item.score is not None else 0
            lines.append(f"{idx}. **[{item.title or '(untitled)'}]({item.url or '#'})** — {points} points")
            if item.summary:
                lines.extend(self._render_blockquote(item.summary))
            lines.extend(self._render_ai_comments(item))
            lines.extend(self._render_translations(item))

        lines.append("")
        return lines

    def _render_reddit(self, items: list[HotItem]) -> list[str]:
        if not items:
            return []

        lines = ["## 💬 Reddit 热帖", ""]
        for idx, item in enumerate(items, 1):
            points = item.score if item.score is not None else 0
            subreddit = self._extract_subreddit(item.url) or "r/unknown"
            lines.append(f"{idx}. **[{item.title or '(untitled)'}]({item.url or '#'})** — {subreddit} · {points} points")
            if item.summary:
                lines.extend(self._render_blockquote(item.summary))
            lines.extend(self._render_ai_comments(item))
            lines.extend(self._render_translations(item))

        lines.append("")
        return lines

    def _render_web_search(self, items: list[HotItem]) -> list[str]:
        if not items:
            return []

        lines = ["## 🔍 Web Search", ""]
        for idx, item in enumerate(items, 1):
            lines.append(f"{idx}. **[{item.title or '(untitled)'}]({item.url or '#'})**")
            if item.summary:
                lines.extend(self._render_blockquote(item.summary))
            lines.extend(self._render_ai_comments(item))
            lines.extend(self._render_translations(item))

        lines.append("")
        return lines

    @staticmethod
    def _render_blockquote(text: str, indent: str = "") -> list[str]:
        if not text:
            return []
        return [f"{indent}> {line}" for line in str(text).splitlines() if line.strip()]

    def _render_ai_comments(self, item: HotItem, indent: str = "") -> list[str]:
        lines: list[str] = []
        comments = item.ai_comments or {}
        for model_id, comment in comments.items():
            if comment:
                lines.extend(self._render_blockquote(f"🤖 **{model_id}**: {comment}", indent=indent))

        if lines:
            return lines

        if not item.ai_comment:
            return []
        return self._render_blockquote(f"🤖 {item.ai_comment}", indent=indent)

    def _render_translations(self, item: HotItem, indent: str = "") -> list[str]:
        lines: list[str] = []
        translations = item.translations or {}
        for model_id, translated in translations.items():
            if not isinstance(translated, dict):
                continue
            title_zh = str(translated.get("title_zh", "")).strip()
            summary_zh = str(translated.get("summary_zh", "")).strip()
            if title_zh:
                lines.extend(self._render_blockquote(f"🌐 **{model_id}** 标题: {title_zh}", indent=indent))
            if summary_zh:
                lines.extend(self._render_blockquote(f"🌐 **{model_id}** 摘要: {summary_zh}", indent=indent))

        if lines:
            return lines

        fallback: list[str] = []
        if item.title_zh:
            fallback.extend(self._render_blockquote(f"🌐 标题: {item.title_zh}", indent=indent))
        if item.summary_zh:
            fallback.extend(self._render_blockquote(f"🌐 摘要: {item.summary_zh}", indent=indent))
        return fallback

    @staticmethod
    def _escape_table(text: str) -> str:
        return str(text).replace("|", "\\|").replace("\n", " ").strip()

    @staticmethod
    def _extract_subreddit(url: str) -> str:
        if not url:
            return ""
        path = urlparse(url).path.strip("/")
        parts = path.split("/")
        if len(parts) >= 2 and parts[0].lower() == "r":
            return f"r/{parts[1]}"
        return ""

    @staticmethod
    def _normalize_source(source: str) -> str:
        key = (source or "").strip().lower().replace("-", "_")
        aliases = {
            "github": "github_trending",
            "githubtrending": "github_trending",
            "github_trending": "github_trending",
            "github_release": "github_releases",
            "githubreleases": "github_releases",
            "github_releases": "github_releases",
            "hn": "hackernews",
            "hacker_news": "hackernews",
            "hackernews": "hackernews",
            "reddit": "reddit",
            "web": "web_search",
            "search": "web_search",
            "websearch": "web_search",
            "web_search": "web_search",
        }
        return aliases.get(key, key)
