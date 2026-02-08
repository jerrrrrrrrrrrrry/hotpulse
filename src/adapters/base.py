"""数据源适配器基类"""

from abc import ABC, abstractmethod

import httpx

from src.models import HotItem


class BaseAdapter(ABC):
    """所有数据源适配器的基类。"""

    def __init__(self, config, http_client: httpx.AsyncClient):
        self.config = config
        self.client = http_client

    @property
    @abstractmethod
    def name(self) -> str:
        """数据源名称，如 'hackernews', 'github_trending'"""
        ...

    @abstractmethod
    async def fetch(self) -> list[HotItem]:
        """抓取热点信息，返回 HotItem 列表。"""
        ...
