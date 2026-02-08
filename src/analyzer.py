from __future__ import annotations

import logging
import re
from typing import Any

import yaml

from src.config import AIConfig
from src.llm_client import LLMClient
from src.models import HotItem
from src.relationship_manager import RelationshipManager, UPDATE_PROMPT

logger = logging.getLogger(__name__)

DEEP_DIVE_PROMPT = """你是一位资深 AI 开发工具与开源生态分析师。请基于给定信息，对单个项目更新做结构化深度解读。

输出要求：
1) 必须覆盖以下 6 个维度，并按顺序输出
2) 语言简洁、可执行、避免空话
3) 结论要明确，给出可操作建议
"""

ANALYZE_ITEMS_PROMPT = """你是一位 AI 工具链趋势分析专家。请综合多个项目更新，输出跨项目影响与行动建议。

请重点关注：
- 每个更新的直接影响
- 跨项目依赖链效应
- 升级时机（立即升级或等待）
- 风险与机会
"""

DEPENDENCY_CHAIN_PROMPT = """你是一位依赖关系风险分析师。请根据触发项目与其邻接关系，判断影响链与升级建议。

输出重点：
1) 哪些项目受到影响
2) 影响严重度（高/中/低）
3) 是否建议现在升级及理由
"""


def _truncate(text: str, limit: int) -> str:
    if not text:
        return ""
    return text[:limit]


def _extract_yaml_text(raw: str) -> str:
    if "```yaml" in raw:
        return raw.split("```yaml", 1)[1].split("```", 1)[0].strip()
    if "```" in raw:
        return raw.split("```", 1)[1].split("```", 1)[0].strip()
    return raw.strip()


def _extract_repo_full_name(item: HotItem) -> str | None:
    sources = [item.url or "", item.title or ""]
    pattern = re.compile(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)")
    for source in sources:
        match = pattern.search(source)
        if not match:
            continue
        candidate = match.group(1).strip("/ ")
        if candidate.count("/") != 1:
            continue
        owner, repo = candidate.split("/", 1)
        if owner and repo:
            return f"{owner}/{repo}"
    return None


class Analyzer:
    def __init__(self, llm_client: LLMClient, config: AIConfig, relationship_manager: RelationshipManager):
        self.llm_client = llm_client
        self.config = config
        self.relationship_manager = relationship_manager

    async def deep_dive(self, item: HotItem, model_id: str) -> str:
        item_objects: list[object] = [item]
        relationship_context = self.relationship_manager.get_context_for_items(item_objects)

        user_message = f"""请对以下项目做深度解读。

项目标题: {item.title}
项目链接: {item.url}
来源: {item.source}
摘要: {item.summary}
已有 AI 评论: {item.ai_comments}
release notes（截断）:
{_truncate(item.release_notes, 2000)}

关系上下文:
{relationship_context or '无'}

请按以下结构输出：

🔍 这是什么
一段话解释该项目/更新是什么以及解决什么问题。

⭐ 核心亮点
本次更新/项目最值得关注的 2-3 个要点。

🎯 对你的影响
作为 AI 开发者 / Claude Code 用户，这对你意味着什么。

🔗 生态关联
与其他被监控项目的关系。

📋 建议
明确建议——立即升级 / 持续关注 / 忽略，并附理由。

📚 相关资源
推荐阅读的链接、文档、讨论帖。
"""

        return await self.llm_client.call(
            model_id,
            DEEP_DIVE_PROMPT,
            user_message,
            max_tokens=3000,
        )

    async def analyze_items(self, items: list[HotItem], model_id: str) -> str:
        item_objects: list[object] = [*items]
        relationship_context = self.relationship_manager.get_context_for_items(item_objects)
        item_lines: list[str] = []
        for index, item in enumerate(items, start=1):
            item_lines.append(
                "\n".join(
                    [
                        f"[{index}] 标题: {item.title}",
                        f"来源: {item.source}",
                        f"摘要: {item.summary}",
                        "release notes（截断）:",
                        _truncate(item.release_notes, 500),
                    ]
                )
            )

        user_message = f"""请对以下多个更新做专家级综合分析：

{chr(10).join(item_lines)}

关系上下文:
{relationship_context or '无'}

请覆盖以下内容：
1) 每个更新的影响分析
2) 跨项目依赖链效应
3) 需要密切关注的建议
4) 是否应立即升级或等待
5) 可能受影响的相关项目
"""

        return await self.llm_client.call(
            model_id,
            ANALYZE_ITEMS_PROMPT,
            user_message,
            max_tokens=4000,
        )

    async def dependency_chain_analysis(self, trigger_item: HotItem, model_id: str) -> str:
        full_name = _extract_repo_full_name(trigger_item)
        if not full_name:
            return ""

        repo_short_name = self.relationship_manager.get_repo_short_name(full_name)
        if not repo_short_name:
            return ""

        neighbors = self.relationship_manager.get_neighbors(repo_short_name, hops=2)
        if not neighbors:
            return ""

        lines = []
        for rel in neighbors:
            lines.append(
                f"- {rel.get('from', '')} --[{rel.get('type', '')}]--> {rel.get('to', '')} (strength={rel.get('strength', '')}, reason={rel.get('reason', '')})"
            )

        user_message = f"""触发更新项目:
标题: {trigger_item.title}
链接: {trigger_item.url}
来源: {trigger_item.source}
摘要: {trigger_item.summary}

触发仓库: {full_name} (short_name={repo_short_name})

1-2 跳关系:
{chr(10).join(lines)}

请回答：
1) 哪些项目会受到影响？
2) 影响严重度（高/中/低）分别如何？
3) 用户是否应该现在升级？给出明确建议与理由。
"""

        return await self.llm_client.call(
            model_id,
            DEPENDENCY_CHAIN_PROMPT,
            user_message,
            max_tokens=2000,
        )

    async def update_relationships(self, items: list[HotItem], model_id: str) -> dict[str, Any]:
        release_notes_items = []
        for item in items:
            if item.release_notes.strip():
                release_notes_items.append(
                    "\n".join(
                        [
                            f"标题: {item.title}",
                            f"链接: {item.url}",
                            f"来源: {item.source}",
                            "release notes:",
                            item.release_notes,
                        ]
                    )
                )

        if not release_notes_items:
            return self.relationship_manager.load()

        current_graph = self.relationship_manager.load()
        current_graph_yaml = yaml.dump(
            current_graph,
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
        )

        user_message = "\n".join(
            [
                "当前关系图：",
                current_graph_yaml,
                "新的 release notes：",
                "\n\n---\n\n".join(release_notes_items),
            ]
        )

        raw = await self.llm_client.call(model_id, UPDATE_PROMPT, user_message, max_tokens=3000)
        changes: dict[str, Any] = {
            "add_relations": [],
            "modify_relations": [],
            "remove_relations": [],
        }

        try:
            parsed = yaml.safe_load(_extract_yaml_text(raw))
            if isinstance(parsed, dict):
                parsed_changes = parsed.get("changes", {})
                if isinstance(parsed_changes, dict):
                    changes = {
                        "add_relations": parsed_changes.get("add_relations", []) or [],
                        "modify_relations": parsed_changes.get("modify_relations", []) or [],
                        "remove_relations": parsed_changes.get("remove_relations", []) or [],
                    }
        except Exception as exc:
            logger.warning(f"Failed to parse relationship updates YAML: {exc}")

        self.relationship_manager.apply_updates(changes)
        self.relationship_manager.save()
        return self.relationship_manager.load()
