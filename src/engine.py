"""HotPulse 抓取引擎 — 协调适配器、AI 评论和报告生成"""
import asyncio
import logging
from datetime import datetime, timezone

import httpx

from src.adapters import get_enabled_adapters
from src.commentator import Commentator
from src.config import AppConfig
from src.models import FetchResult, HotItem, Report
from src.reporter import Reporter

logger = logging.getLogger(__name__)


class Engine:
    """抓取引擎：协调所有数据源适配器，生成 AI 评论，保存报告。"""

    def __init__(
        self,
        config: AppConfig,
        commentator: Commentator | None = None,
        reporter: Reporter | None = None,
        analyzer=None,
        relationship_manager=None,
    ):
        self.config = config
        self.commentator = commentator or Commentator(config.ai)
        self.reporter = reporter or Reporter(config.report)
        self.analyzer = analyzer
        self.relationship_manager = relationship_manager

    async def run(self) -> Report:
        """执行一次完整的抓取流程。

        1. 并发调用所有启用的适配器
        2. 为每个数据源的结果生成 AI 评论
        3. 保存报告（JSON + Markdown）
        4. 清理过期报告
        """
        now = datetime.now(timezone.utc)
        logger.info("开始抓取热点信息...")

        async with httpx.AsyncClient(timeout=30.0) as client:
            adapters = get_enabled_adapters(self.config, client)
            if not adapters:
                logger.warning("没有启用的数据源")
                return Report(timestamp=now.isoformat())

            logger.info(f"启用的数据源: {[a.name for a in adapters]}")

            # 并发抓取所有数据源
            tasks = [self._fetch_one(a) for a in adapters]
            results = await asyncio.gather(*tasks, return_exceptions=False)

        # Split trending results by dimension into separate FetchResults
        split_results: list[FetchResult] = []
        for result in results:
            if result.source == "github_trending" and result.items:
                # Group items by dimension
                dim_groups: dict[str, list[HotItem]] = {}
                for item in result.items:
                    dim = item.dimension or "daily"
                    dim_groups.setdefault(dim, []).append(item)
                # Create separate FetchResult per dimension
                for dim, items in dim_groups.items():
                    split_results.append(
                        FetchResult(
                            source=f"github_trending_{dim}",
                            items=items,
                        )
                    )
            else:
                split_results.append(result)
        results = split_results

        # AI 评论
        for result in results:
            if result.items and not result.error:
                try:
                    result.items = await self.commentator.comment_items(result.items)
                except Exception as e:
                    logger.warning(f"AI 评论失败 [{result.source}]: {e}")

        # AI 翻译（中文标题 + 中文摘要）
        for result in results:
            if result.items and not result.error:
                try:
                    result.items = await self.commentator.translate_items(result.items)
                except Exception as e:
                    logger.warning(f"AI 翻译失败 [{result.source}]: {e}")

        # Update relationship graph if analyzer available
        if self.analyzer and self.relationship_manager:
            try:
                all_items = [item for result in results for item in result.items if item.release_notes]
                if all_items:
                    mid = self.config.ai.default_model
                    await self.analyzer.update_relationships(all_items, mid)
            except Exception as e:
                logger.warning(f"关系图更新失败: {e}")

        # Sort results by display_order
        display_order = self.config.display_order

        def sort_key(r: FetchResult) -> int:
            try:
                return display_order.index(r.source)
            except ValueError:
                return len(display_order)

        results.sort(key=sort_key)

        # 构建报告
        report = Report(timestamp=now.isoformat(), results=results)

        # 保存
        try:
            json_path, md_path = self.reporter.save(report)
            logger.info(f"报告已保存: {json_path}, {md_path}")
        except Exception as e:
            logger.error(f"报告保存失败: {e}")

        # 清理旧报告
        try:
            self.reporter.cleanup_old()
        except Exception as e:
            logger.warning(f"清理旧报告失败: {e}")

        total_items = sum(len(r.items) for r in results)
        errors = [r.source for r in results if r.error]
        logger.info(f"抓取完成: {total_items} 条信息, {len(errors)} 个数据源出错")
        if errors:
            logger.warning(f"出错的数据源: {errors}")

        return report

    async def _fetch_one(self, adapter) -> FetchResult:
        """抓取单个数据源，捕获异常。"""
        try:
            logger.info(f"正在抓取: {adapter.name}")
            items = await adapter.fetch()
            logger.info(f"[{adapter.name}] 获取 {len(items)} 条")
            return FetchResult(source=adapter.name, items=items)
        except Exception as e:
            logger.error(f"[{adapter.name}] 抓取失败: {e}")
            return FetchResult(source=adapter.name, error=str(e))
