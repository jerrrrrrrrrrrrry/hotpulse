"""AI 评论与翻译模块 — 支持多模型"""
import logging

from src.config import AIConfig
from src.llm_client import LLMClient
from src.models import HotItem

logger = logging.getLogger(__name__)
BATCH_SIZE = 8


class Commentator:
    """多模型 AI 评论与翻译生成器。"""

    def __init__(self, config: AIConfig, llm_client: LLMClient | None = None):
        self.config = config
        self.llm_client = llm_client or LLMClient(config)

    async def comment_items(self, items: list[HotItem], model_id: str | None = None) -> list[HotItem]:
        """Generate AI comments with selected/default model.

        Comments are stored in item.ai_comments[model_id] and do not overwrite
        comments from other models. Legacy ai_comment is synced for default model.
        """
        if not self.config.enabled:
            return items

        mid = model_id or self.config.default_model
        mc = next((m for m in self.config.models if m.id == mid), None)
        if not mc or not self.llm_client.has_credentials(mid):
            return items

        for i in range(0, len(items), BATCH_SIZE):
            batch = items[i : i + BATCH_SIZE]
            try:
                comments = await self._comment_batch(batch, mid)
                for item, comment in zip(batch, comments):
                    item.ai_comments[mid] = comment
                    if mid == self.config.default_model:
                        item.ai_comment = comment
            except Exception as e:
                logger.warning(f"AI 评论生成失败 [{mc.name}]（批次 {i // BATCH_SIZE + 1}）: {e}")

        return items

    async def _comment_batch(self, items: list[HotItem], mid: str) -> list[str]:
        """Comment a batch of items."""
        lines = []
        for idx, item in enumerate(items, 1):
            line = f"{idx}. [{item.source}] {item.title}"
            if item.summary:
                line += f" — {item.summary[:100]}"
            if item.stars:
                line += f" (⭐{item.stars})"
            if item.score:
                line += f" ({item.score} points)"
            lines.append(line)

        user_msg = "请对以下每条热点信息各给出一句简短的中文点评（每条一行，格式：序号. 评论内容）：\n\n" + "\n".join(lines)
        raw_text = await self.llm_client.call(mid, system_prompt=self.config.prompt, user_message=user_msg, max_tokens=1000)
        return self._parse_comments(raw_text, len(items))

    def _parse_comments(self, text: str, expected_count: int) -> list[str]:
        """Parse numbered comments from LLM response."""
        lines = [line.strip() for line in text.strip().split("\n") if line.strip()]
        comments = []
        for line in lines:
            cleaned = line
            for sep in [". ", "、", "） ", ") "]:
                if len(cleaned) > 2 and cleaned[0].isdigit():
                    idx = cleaned.find(sep)
                    if 0 < idx <= 3:
                        cleaned = cleaned[idx + len(sep) :]
                        break
            comments.append(cleaned)
        if len(comments) < expected_count:
            comments.extend([""] * (expected_count - len(comments)))
        return comments[:expected_count]

    async def translate_items(self, items: list[HotItem], model_id: str | None = None) -> list[HotItem]:
        """Batch translate items. Sends multiple items per LLM call for efficiency.

        Translations are stored in item.translations[model_id] and do not overwrite
        translations from other models. Legacy title_zh/summary_zh are synced.
        """
        if not self.config.enabled:
            return items

        mid = model_id or self.config.default_model
        mc = next((m for m in self.config.models if m.id == mid), None)
        if not mc or not self.llm_client.has_credentials(mid):
            return items

        # 过滤出尚未翻译的条目
        pending = [(i, item) for i, item in enumerate(items) if mid not in item.translations]
        if not pending:
            return items

        for batch_start in range(0, len(pending), BATCH_SIZE):
            batch = pending[batch_start : batch_start + BATCH_SIZE]
            # Items with long release_notes are translated individually
            long_rn = [(orig_idx, item) for orig_idx, item in batch if len(item.release_notes) > 500]
            short_rn = [(orig_idx, item) for orig_idx, item in batch if len(item.release_notes) <= 500]

            for orig_idx, item in long_rn:
                try:
                    await self.translate_item(item, mid)
                except Exception as e:
                    logger.warning(f"单条翻译失败 [{mc.name}] [{item.title[:30]}]: {e}")

            if short_rn:
                try:
                    results = await self._translate_batch([item for _, item in short_rn], mid)
                    for (orig_idx, item), result in zip(short_rn, results):
                        title_zh, summary_zh, release_notes_zh = result
                        translation: dict[str, str] = {"title_zh": title_zh, "summary_zh": summary_zh}
                        if item.release_notes and release_notes_zh:
                            translation["release_notes_zh"] = release_notes_zh
                        item.translations[mid] = translation
                        if mid == self.config.default_model:
                            item.title_zh = title_zh
                            item.summary_zh = summary_zh
                except Exception as e:
                    logger.warning(f"批量翻译失败 [{mc.name}]（批次 {batch_start // BATCH_SIZE + 1}）: {e}")

        return items

    async def _translate_batch(self, items: list[HotItem], mid: str) -> list[tuple[str, str, str]]:
        """Translate a batch of items in one LLM call."""
        lines = []
        has_any_release_notes = False
        for idx, item in enumerate(items, 1):
            line = f"{idx}. 标题: {item.title}"
            if item.summary:
                line += f"\n   摘要: {item.summary[:200]}"
            if item.release_notes:
                has_any_release_notes = True
                line += f"\n   发布日志: {item.release_notes[:500]}"
            lines.append(line)

        format_line = "序号. 标题: <中文标题> | 摘要: <中文摘要>"
        if has_any_release_notes:
            format_line += " | 发布日志: <中文翻译>"

        user_msg = (
            "请将以下每条内容翻译成简洁的中文，保持技术术语准确。\n"
            "注意：GitHub 仓库名（如 owner/repo-name 格式）保持原样不翻译。\n"
            "每条输出格式（严格按序号）：\n"
            f"{format_line}\n\n"
            + "\n".join(lines)
        )

        raw = await self.llm_client.call(
            mid,
            system_prompt="你是一个专业的科技文章翻译者，翻译简洁准确，保留专有名词。严格按照要求的格式输出。",
            user_message=user_msg,
            max_tokens=2000,
        )
        return self._parse_translations(raw, len(items))

    def _parse_translations(self, text: str, expected_count: int) -> list[tuple[str, str, str]]:
        """Parse batch translation response."""
        results: list[tuple[str, str, str]] = []
        for line in text.strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            cleaned = line
            for sep in [". ", "、", "） ", ") "]:
                if len(cleaned) > 1 and cleaned[0].isdigit():
                    idx = cleaned.find(sep)
                    if 0 < idx <= 3:
                        cleaned = cleaned[idx + len(sep):]
                        break

            title_zh = ""
            summary_zh = ""
            release_notes_zh = ""
            parts = cleaned.split("|")
            title_part = parts[0].strip() if len(parts) > 0 else ""
            summary_part = parts[1].strip() if len(parts) > 1 else ""
            rn_part = parts[2].strip() if len(parts) > 2 else ""

            for prefix in ["标题:", "标题："]:
                if title_part.startswith(prefix):
                    title_part = title_part[len(prefix):].strip()
            title_zh = title_part

            for prefix in ["摘要:", "摘要："]:
                if summary_part.startswith(prefix):
                    summary_part = summary_part[len(prefix):].strip()
            summary_zh = summary_part

            for prefix in ["发布日志:", "发布日志："]:
                if rn_part.startswith(prefix):
                    rn_part = rn_part[len(prefix):].strip()
            release_notes_zh = rn_part

            if title_zh:
                results.append((title_zh, summary_zh, release_notes_zh))

        while len(results) < expected_count:
            results.append(("", "", ""))
        return results[:expected_count]

    async def translate_item(self, item: HotItem, model_id: str | None = None) -> HotItem:
        """Translate one item and store in item.translations[model_id].

        Translations from other models are preserved. Legacy title_zh/summary_zh
        are synced to the latest translation.
        """
        if not self.config.enabled:
            return item

        mid = model_id or self.config.default_model
        mc = next((m for m in self.config.models if m.id == mid), None)
        if not mc or not self.llm_client.has_credentials(mid):
            return item

        if mid in item.translations:
            return item

        try:
            parts = [f"标题: {item.title}"]
            if item.summary:
                parts.append(f"摘要: {item.summary[:300]}")
            has_release_notes = bool(item.release_notes)
            if has_release_notes:
                parts.append(f"发布日志: {item.release_notes[:2000]}")

            format_lines = "标题: <中文标题>\n摘要: <中文摘要>"
            if has_release_notes:
                format_lines += "\n发布日志: <中文翻译>"

            user_msg = (
                "请将以下内容翻译成简洁的中文，保持技术术语准确。\n"
                "注意：GitHub 仓库名（如 owner/repo-name 格式）保持原样不翻译。\n"
                "直接输出翻译结果，格式：\n"
                f"{format_lines}\n\n"
                + "\n".join(parts)
            )

            max_tokens = 800 if has_release_notes else 500
            raw = await self.llm_client.call(
                mid,
                system_prompt="你是一个专业的科技文章翻译者，翻译简洁准确，保留专有名词。",
                user_message=user_msg,
                max_tokens=max_tokens,
            )

            title_zh = ""
            summary_zh = ""
            release_notes_zh = ""
            for line in raw.strip().split("\n"):
                line = line.strip()
                if line.startswith("标题:") or line.startswith("标题："):
                    title_zh = line.split(":", 1)[-1].split("：", 1)[-1].strip()
                elif line.startswith("摘要:") or line.startswith("摘要："):
                    summary_zh = line.split(":", 1)[-1].split("：", 1)[-1].strip()
                elif line.startswith("发布日志:") or line.startswith("发布日志："):
                    release_notes_zh = line.split(":", 1)[-1].split("：", 1)[-1].strip()

            if not title_zh:
                title_zh = raw.strip().split("\n")[0].strip()

            translation = {"title_zh": title_zh, "summary_zh": summary_zh}
            if has_release_notes:
                translation["release_notes_zh"] = release_notes_zh
            item.translations[mid] = translation
            item.title_zh = title_zh
            item.summary_zh = summary_zh

        except Exception as e:
            logger.warning(f"翻译失败 [{mc.name}] [{item.title[:30]}]: {e}")

        return item

    def get_available_models(self) -> list[dict[str, str]]:
        """Return list of available models for frontend."""
        return self.llm_client.get_available_models()
