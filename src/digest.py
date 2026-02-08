from __future__ import annotations

import re

from src.config import AIConfig
from src.llm_client import LLMClient
from src.models import HotItem, Report

FETCH_SUMMARY_SYSTEM_PROMPT = """你是一位 AI 编程工具生态分析师。请对以下一次抓取的热点信息生成中文概述。
要求：
1. 标题式概述，概括关键事件
2. 重大发布/更新置顶，添加 ⚠️ 注意标记
3. 标注被监控项目之间的依赖链影响
4. 简洁有力，不超过 500 字
"""

WEEKLY_DIGEST_SYSTEM_PROMPT = """你是一位 AI 编程工具生态的资深分析师。请根据以下一周内的抓取摘要和重大发布信息，生成一份全面的周度分析报告。
要求：
1. 重大发布及其影响
2. 跨项目依赖链更新及其含义
3. 获得显著关注的 trending 项目
4. 可操作建议（立即升级 / 等待 / 观望）
5. 生态系统趋势和模式
请用中文输出，结构清晰，使用 Markdown 格式。
"""

_VERSION_LIKE_PATTERN = re.compile(r"(?:^|\b)(?:v)?\d+(?:\.\d+){1,3}(?:\b|$)", re.IGNORECASE)
_WEEKLY_INPUT_CHAR_LIMIT = 5000


class DigestGenerator:
    def __init__(self, llm_client: LLMClient, config: AIConfig):
        self.llm_client = llm_client
        self.config = config

    async def generate_fetch_summary(self, report: Report, model_id: str) -> str:
        items: list[HotItem] = []
        for result in report.results:
            items.extend(result.items)

        if not items:
            return ""

        item_blocks: list[str] = []
        for idx, item in enumerate(items, start=1):
            lines = [
                f"[{idx}] source: {item.source or 'unknown'}",
                f"title: {item.title}",
                f"summary: {item.summary or '(none)'}",
            ]
            if item.stars is not None:
                lines.append(f"stars: {item.stars}")
            if item.score is not None:
                lines.append(f"score: {item.score}")
            if item.release_notes:
                lines.append(f"release_notes: {item.release_notes[:500]}")
            item_blocks.append("\n".join(lines))

        user_message = "\n\n".join(item_blocks)
        return await self.llm_client.call(
            model_id,
            FETCH_SUMMARY_SYSTEM_PROMPT,
            user_message,
            max_tokens=2000,
        )

    async def generate_weekly_digest(self, reports: list[Report], model_id: str) -> str:
        if not reports:
            return ""

        summary_lines: list[str] = []
        for idx, report in enumerate(reports, start=1):
            text = report.fetch_summary.strip()
            if text:
                summary_lines.append(f"[{idx}] {text}")

        release_lines: list[str] = []
        release_index = 1
        for report in reports:
            for result in report.results:
                for item in result.items:
                    has_version_in_title = bool(_VERSION_LIKE_PATTERN.search(item.title))
                    has_high_attention = (item.stars or 0) > 1000
                    if not (has_version_in_title or has_high_attention):
                        continue

                    parts = [
                        f"[{release_index}] source: {item.source or result.source or 'unknown'}",
                        f"title: {item.title}",
                    ]
                    if item.summary:
                        parts.append(f"summary: {item.summary}")
                    if item.stars is not None:
                        parts.append(f"stars: {item.stars}")
                    if item.score is not None:
                        parts.append(f"score: {item.score}")
                    if item.release_notes:
                        parts.append(f"release_notes: {item.release_notes[:500]}")
                    release_lines.append("\n".join(parts))
                    release_index += 1

        sections: list[str] = []
        if summary_lines:
            sections.append("## Weekly Fetch Summaries\n" + "\n\n".join(summary_lines))
        if release_lines:
            sections.append("## Major Releases\n" + "\n\n".join(release_lines))

        if not sections:
            return ""

        user_message = "\n\n".join(sections)
        if len(user_message) > _WEEKLY_INPUT_CHAR_LIMIT:
            user_message = user_message[:_WEEKLY_INPUT_CHAR_LIMIT]

        return await self.llm_client.call(
            model_id,
            WEEKLY_DIGEST_SYSTEM_PROMPT,
            user_message,
            max_tokens=4000,
        )
