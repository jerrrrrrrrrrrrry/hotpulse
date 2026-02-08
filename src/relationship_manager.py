from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from src.config import AIConfig
from src.llm_client import LLMClient

logger = logging.getLogger(__name__)

RELATIONSHIPS_PATH = Path("config/repo_relationships.yaml")

# Prompt for initial generation
INIT_PROMPT = """你是一位 AI 编程工具生态专家。请根据以下仓库列表及其描述，生成它们之间的关系图。

关系类型：
- depends_on: A 直接依赖 B
- ecosystem: A 是 B 的生态工具
- competitive: A 和 B 是竞品
- community: A 是 B 的社区资源

请严格按以下 YAML 格式输出（只输出 YAML，不要其他内容）：

repos:
  short-name:
    full_name: "owner/repo"
    category: "core-tool|ecosystem|competitive|community|dependency"
    description: "简短描述"

relations:
  - from: short-name-a
    to: short-name-b
    type: depends_on
    strength: 0.9
    reason: "解释原因"
    user_locked: false
"""

# Prompt for incremental update
UPDATE_PROMPT = """你是一位 AI 编程工具生态专家。根据以下新的 release notes 信息，判断是否需要更新仓库关系图。

当前关系图：
{current_graph}

新的 release notes：
{release_notes}

如果需要更新，请输出需要变更的内容（YAML 格式）：
changes:
  add_relations: []  # 新增的关系
  modify_relations: []  # 修改的关系（包含完整字段）
  remove_relations: []  # 删除的关系（from + to）

如果不需要更新，输出：
changes:
  add_relations: []
  modify_relations: []
  remove_relations: []
"""


class RelationshipManager:
    def __init__(
        self,
        llm_client: LLMClient | None = None,
        config: AIConfig | None = None,
        path: Path | None = None,
    ):
        self.llm_client = llm_client
        self.config = config
        self._path = path or RELATIONSHIPS_PATH
        self._cache: dict[str, Any] | None = None

    def load(self) -> dict[str, Any]:
        """Load relationship graph from YAML, with memory cache."""
        if self._cache is not None:
            return self._cache
        if not self._path.exists():
            self._cache = {
                "version": 1,
                "last_updated": "",
                "last_updated_by": "",
                "repos": {},
                "relations": [],
            }
            return self._cache
        try:
            data = yaml.safe_load(self._path.read_text(encoding="utf-8")) or {}
            if not isinstance(data, dict):
                data = {}
            self._cache = {
                "version": data.get("version", 1),
                "last_updated": data.get("last_updated", ""),
                "last_updated_by": data.get("last_updated_by", ""),
                "repos": data.get("repos", {}),
                "relations": data.get("relations", []),
            }
        except Exception as e:
            logger.warning(f"Failed to load relationships: {e}")
            self._cache = {
                "version": 1,
                "last_updated": "",
                "last_updated_by": "",
                "repos": {},
                "relations": [],
            }
        return self._cache

    def save(self, data: dict[str, Any] | None = None, updated_by: str = "llm") -> None:
        """Save relationship graph to YAML."""
        if data is None:
            data = self._cache or self.load()
        data["last_updated"] = datetime.now(timezone.utc).isoformat()
        data["last_updated_by"] = updated_by
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            yaml.dump(data, allow_unicode=True, default_flow_style=False, sort_keys=False),
            encoding="utf-8",
        )
        self._cache = data

    def invalidate_cache(self) -> None:
        """Force reload on next access."""
        self._cache = None

    def get_neighbors(self, repo_short_name: str, hops: int = 2) -> list[dict[str, Any]]:
        """Get 1-N hop neighbors of a repo from the relationship graph."""
        graph = self.load()
        relations = graph.get("relations", [])

        visited: set[str] = {repo_short_name}
        frontier: set[str] = {repo_short_name}
        result_relations: list[dict[str, Any]] = []

        for _ in range(hops):
            next_frontier: set[str] = set()
            for rel in relations:
                fr = rel.get("from", "")
                to = rel.get("to", "")
                if fr in frontier and to not in visited:
                    next_frontier.add(to)
                    result_relations.append(rel)
                elif to in frontier and fr not in visited:
                    next_frontier.add(fr)
                    result_relations.append(rel)
            visited.update(next_frontier)
            frontier = next_frontier
            if not frontier:
                break

        return result_relations

    def get_repo_short_name(self, full_name: str) -> str | None:
        """Find short name for a full_name like 'owner/repo'."""
        graph = self.load()
        for short, info in graph.get("repos", {}).items():
            if isinstance(info, dict) and info.get("full_name", "").lower() == full_name.lower():
                return short
        return None

    def get_context_for_items(self, items: list[object]) -> str:
        """Build relationship context string for a list of HotItems."""
        graph = self.load()
        if not graph.get("repos") and not graph.get("relations"):
            return ""

        relevant_repos: set[str] = set()
        for item in items:
            # Try to match item title/url to a repo
            title = getattr(item, "title", "")
            url = getattr(item, "url", "")
            for short, info in graph.get("repos", {}).items():
                if isinstance(info, dict):
                    fn = info.get("full_name", "")
                    if fn and (fn.lower() in title.lower() or fn.lower() in url.lower()):
                        relevant_repos.add(short)

        if not relevant_repos:
            return ""

        # Collect all relations involving these repos (1-2 hops)
        all_relations: list[dict[str, object]] = []
        for repo in relevant_repos:
            all_relations.extend(self.get_neighbors(repo, hops=2))

        # Deduplicate
        seen: set[str] = set()
        unique: list[dict[str, object]] = []
        for rel in all_relations:
            key = f"{rel.get('from')}->{rel.get('to')}"
            if key not in seen:
                seen.add(key)
                unique.append(rel)

        if not unique:
            return ""

        lines = ["已知仓库关系："]
        for rel in unique:
            fr = rel.get("from", "")
            to = rel.get("to", "")
            rtype = rel.get("type", "")
            reason = rel.get("reason", "")
            lines.append(f"- {fr} --[{rtype}]--> {to}: {reason}")

        return "\n".join(lines)

    def apply_updates(self, changes: dict[str, Any]) -> None:
        """Apply LLM-suggested changes, skipping user_locked relations."""
        graph = self.load()
        relations = graph.get("relations", [])

        # Build index for quick lookup
        def rel_key(r: dict[str, object]) -> str:
            return f"{r.get('from', '')}:{r.get('to', '')}"

        locked_keys: set[str] = set()
        for r in relations:
            if r.get("user_locked", False):
                locked_keys.add(rel_key(r))

        # Remove
        for rem in changes.get("remove_relations", []):
            key = f"{rem.get('from', '')}:{rem.get('to', '')}"
            if key not in locked_keys:
                relations = [r for r in relations if rel_key(r) != key]

        # Modify
        for mod in changes.get("modify_relations", []):
            key = rel_key(mod)
            if key not in locked_keys:
                for i, r in enumerate(relations):
                    if rel_key(r) == key:
                        relations[i] = mod
                        break

        # Add
        for add in changes.get("add_relations", []):
            key = rel_key(add)
            existing = any(rel_key(r) == key for r in relations)
            if not existing:
                if "user_locked" not in add:
                    add["user_locked"] = False
                relations.append(add)

        graph["relations"] = relations
        self._cache = graph

    async def generate_initial(self, repos: list[str], model_id: str) -> None:
        """Generate initial relationship graph from repo list using LLM."""
        if not self.llm_client:
            return

        # Build repo descriptions
        repo_lines = []
        for repo in repos:
            repo_lines.append(f"- {repo}")

        user_msg = "仓库列表：\n" + "\n".join(repo_lines)

        raw = await self.llm_client.call(model_id, INIT_PROMPT, user_msg, max_tokens=4000)

        # Parse YAML from response
        try:
            # Try to extract YAML block
            yaml_text = raw
            if "```yaml" in raw:
                yaml_text = raw.split("```yaml", 1)[1].split("```", 1)[0]
            elif "```" in raw:
                yaml_text = raw.split("```", 1)[1].split("```", 1)[0]

            parsed = yaml.safe_load(yaml_text)
            if isinstance(parsed, dict):
                graph = self.load()
                if isinstance(parsed.get("repos"), dict):
                    graph["repos"] = parsed["repos"]
                if isinstance(parsed.get("relations"), list):
                    # Ensure all relations have user_locked field
                    for rel in parsed["relations"]:
                        if isinstance(rel, dict) and "user_locked" not in rel:
                            rel["user_locked"] = False
                    graph["relations"] = parsed["relations"]
                self.save(graph, updated_by="llm")
        except Exception as e:
            logger.warning(f"Failed to parse initial relationship graph: {e}")
