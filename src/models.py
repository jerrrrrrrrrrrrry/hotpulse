from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class HotItem:
    title: str
    url: str
    source: str
    timestamp: str
    summary: str = ""
    stars: int | None = None
    score: int | None = None
    language: str | None = None
    ai_comment: str = ""
    title_zh: str = ""
    summary_zh: str = ""
    # 多模型评论: {"claude-haiku": "评论内容", "gpt4o": "评论内容"}
    ai_comments: dict = field(default_factory=dict)
    # 多模型翻译: {"claude-haiku": {"title_zh": "...", "summary_zh": "..."}}
    translations: dict = field(default_factory=dict)
    # 完整 release notes（保留 markdown）
    release_notes: str = ""
    # Trending 时间维度: "daily" / "weekly" / "monthly"
    dimension: str = ""
    # 深度解读: {"model_id": "analysis text"}
    deep_dives: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> HotItem:
        return cls(
            title=data.get("title", ""),
            url=data.get("url", ""),
            source=data.get("source", ""),
            timestamp=data.get("timestamp", ""),
            summary=data.get("summary", ""),
            stars=data.get("stars"),
            score=data.get("score"),
            language=data.get("language"),
            ai_comment=data.get("ai_comment", ""),
            title_zh=data.get("title_zh", ""),
            summary_zh=data.get("summary_zh", ""),
            ai_comments=data.get("ai_comments", {}),
            translations=data.get("translations", {}),
            release_notes=data.get("release_notes", ""),
            dimension=data.get("dimension", ""),
            deep_dives=data.get("deep_dives", {}),
        )


@dataclass
class FetchResult:
    source: str
    items: list[HotItem] = field(default_factory=list)
    fetched_at: str = ""
    error: str | None = None

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "items": [item.to_dict() for item in self.items],
            "fetched_at": self.fetched_at,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, data: dict) -> FetchResult:
        return cls(
            source=data.get("source", ""),
            items=[HotItem.from_dict(item) for item in data.get("items", [])],
            fetched_at=data.get("fetched_at", ""),
            error=data.get("error"),
        )


@dataclass
class Report:
    timestamp: str
    results: list[FetchResult] = field(default_factory=list)
    fetch_summary: str = ""
    fetch_summary_model: str = ""
    fetch_summary_ts: str = ""
    analyses: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "results": [result.to_dict() for result in self.results],
            "fetch_summary": self.fetch_summary,
            "fetch_summary_model": self.fetch_summary_model,
            "fetch_summary_ts": self.fetch_summary_ts,
            "analyses": self.analyses,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Report:
        return cls(
            timestamp=data.get("timestamp", ""),
            results=[FetchResult.from_dict(result) for result in data.get("results", [])],
            fetch_summary=data.get("fetch_summary", ""),
            fetch_summary_model=data.get("fetch_summary_model", ""),
            fetch_summary_ts=data.get("fetch_summary_ts", ""),
            analyses=data.get("analyses", []),
        )
