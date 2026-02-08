"""HotPulse 定时调度器"""
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from src.config import AppConfig

logger = logging.getLogger(__name__)


def setup_scheduler(engine, config: AppConfig) -> AsyncIOScheduler:
    """创建并配置定时调度器。

    Args:
        engine: Engine 实例
        config: 应用配置

    Returns:
        配置好的调度器（未启动）
    """
    scheduler = AsyncIOScheduler()
    interval = config.schedule.interval_minutes

    if interval > 0:
        scheduler.add_job(
            engine.run,
            "interval",
            minutes=interval,
            id="hotpulse_fetch",
            name="定时抓取热点信息",
            replace_existing=True,
        )
        logger.info(f"定时任务已配置: 每 {interval} 分钟抓取一次")
    else:
        logger.info("定时抓取已禁用 (interval_minutes=0)")

    return scheduler
