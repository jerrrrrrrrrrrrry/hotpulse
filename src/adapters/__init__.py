"""HotPulse 数据源适配器注册表"""
import httpx

from src.adapters.base import BaseAdapter
from src.adapters.github_trending import GitHubTrendingAdapter
from src.adapters.github_releases import GitHubReleasesAdapter
from src.adapters.hackernews import HackerNewsAdapter
from src.adapters.reddit import RedditAdapter
from src.adapters.web_search import WebSearchAdapter
from src.config import AppConfig

ADAPTER_REGISTRY: dict[str, type] = {
    "github_trending": GitHubTrendingAdapter,
    "github_releases": GitHubReleasesAdapter,
    "hackernews": HackerNewsAdapter,
    "reddit": RedditAdapter,
    "web_search": WebSearchAdapter,
}


def get_enabled_adapters(config: AppConfig, http_client: httpx.AsyncClient) -> list[BaseAdapter]:
    """根据配置返回所有已启用的适配器实例。"""
    adapters = []
    for name, adapter_cls in ADAPTER_REGISTRY.items():
        source_config = getattr(config.sources, name, None)
        if source_config and getattr(source_config, "enabled", False):
            adapters.append(adapter_cls(config=source_config, http_client=http_client))
    return adapters
