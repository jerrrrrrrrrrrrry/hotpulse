from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class ScheduleConfig:
    interval_minutes: int = 60


@dataclass
class GitHubTrendingConfig:
    enabled: bool = True
    languages: list[str] = field(default_factory=list)
    since: list[str] = field(default_factory=lambda: ["daily", "weekly", "monthly"])


@dataclass
class GitHubReleasesConfig:
    enabled: bool = True
    repos: list[str] = field(default_factory=list)


@dataclass
class HackerNewsConfig:
    enabled: bool = True
    keywords: list[str] = field(default_factory=lambda: ["AI", "Claude", "LLM"])
    min_score: int = 50


@dataclass
class RedditConfig:
    enabled: bool = True
    subreddits: list[str] = field(default_factory=list)


@dataclass
class WebSearchConfig:
    enabled: bool = True
    queries: list[str] = field(default_factory=list)


@dataclass
class SourcesConfig:
    github_trending: GitHubTrendingConfig = field(default_factory=GitHubTrendingConfig)
    github_releases: GitHubReleasesConfig = field(default_factory=GitHubReleasesConfig)
    hackernews: HackerNewsConfig = field(default_factory=HackerNewsConfig)
    reddit: RedditConfig = field(default_factory=RedditConfig)
    web_search: WebSearchConfig = field(default_factory=WebSearchConfig)


@dataclass
class LLMModelConfig:
    """单个 LLM 模型配置"""
    id: str = ""
    name: str = ""
    api_type: str = "openai"
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    auth_file: str = ""
    auth_provider: str = "openai"
    model: str = "gpt-4o-mini"


@dataclass
class AIConfig:
    enabled: bool = True
    default_model: str = ""
    prompt: str = ""
    models: list[LLMModelConfig] = field(default_factory=list)


@dataclass
class ReportConfig:
    output_dir: str = "./reports"
    format: str = "markdown"
    keep_days: int = 30


@dataclass
class AppConfig:
    schedule: ScheduleConfig = field(default_factory=ScheduleConfig)
    sources: SourcesConfig = field(default_factory=SourcesConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    report: ReportConfig = field(default_factory=ReportConfig)
    display_order: list[str] = field(default_factory=lambda: [
        "github_releases", "github_trending_daily", "github_trending_weekly",
        "github_trending_monthly", "web_search", "hackernews", "reddit"
    ])


def _as_str_list(value: object, default: list[str]) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    return default


def _parse_since(value) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, str):
        return [value]
    return ["daily", "weekly", "monthly"]


def load_config(path: str = "config.yaml") -> AppConfig:
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    raw_data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw_data, dict):
        raw_data = {}

    schedule_data = raw_data.get("schedule", {}) if isinstance(raw_data.get("schedule", {}), dict) else {}

    sources_data = raw_data.get("sources", {}) if isinstance(raw_data.get("sources", {}), dict) else {}
    github_trending_data = (
        sources_data.get("github_trending", {}) if isinstance(sources_data.get("github_trending", {}), dict) else {}
    )
    github_releases_data = (
        sources_data.get("github_releases", {}) if isinstance(sources_data.get("github_releases", {}), dict) else {}
    )
    hackernews_data = sources_data.get("hackernews", {}) if isinstance(sources_data.get("hackernews", {}), dict) else {}
    reddit_data = sources_data.get("reddit", {}) if isinstance(sources_data.get("reddit", {}), dict) else {}
    web_search_data = sources_data.get("web_search", {}) if isinstance(sources_data.get("web_search", {}), dict) else {}

    ai_data = raw_data.get("ai", {}) if isinstance(raw_data.get("ai", {}), dict) else {}
    report_data = raw_data.get("report", {}) if isinstance(raw_data.get("report", {}), dict) else {}

    # 解析多模型配置
    ai_models = []
    models_raw = ai_data.get("models", {})
    if isinstance(models_raw, dict):
        for model_id, model_data in models_raw.items():
            if isinstance(model_data, dict):
                mc = LLMModelConfig(
                    id=str(model_id),
                    name=str(model_data.get("name", model_id)),
                    api_type=str(model_data.get("api_type", "openai")),
                    base_url=str(model_data.get("base_url", "https://api.openai.com/v1")),
                    api_key=str(model_data.get("api_key", "")),
                    auth_file=str(model_data.get("auth_file", "")),
                    auth_provider=str(model_data.get("auth_provider", "openai")),
                    model=str(model_data.get("model", model_id)),
                )
                # 环境变量覆盖: HOTPULSE_API_KEY_{MODEL_ID} (大写，- 兼容为 _)
                model_env_suffix = str(model_id).upper().replace("-", "_")
                env_key = os.getenv(f"HOTPULSE_API_KEY_{model_env_suffix}") or os.getenv(
                    f"HOTPULSE_API_KEY_{model_id.upper()}"
                )
                if env_key:
                    mc.api_key = env_key

                # auth file 覆盖: HOTPULSE_AUTH_FILE_{MODEL_ID}
                env_auth_file = os.getenv(f"HOTPULSE_AUTH_FILE_{model_env_suffix}") or os.getenv(
                    f"HOTPULSE_AUTH_FILE_{model_id.upper()}"
                )
                if env_auth_file:
                    mc.auth_file = env_auth_file

                ai_models.append(mc)

    # 通用环境变量覆盖默认模型配置
    env_api_key = os.getenv("HOTPULSE_API_KEY")
    env_auth_file_default = os.getenv("HOTPULSE_AUTH_FILE")

    ai_config = AIConfig(
        enabled=bool(ai_data.get("enabled", True)),
        default_model=str(ai_data.get("default_model", "")),
        prompt=str(ai_data.get("prompt", "")),
        models=ai_models,
    )

    # 如果设了通用环境变量，给默认模型覆盖
    if ai_config.default_model:
        for mc in ai_config.models:
            if mc.id == ai_config.default_model:
                if env_api_key and not mc.api_key:
                    mc.api_key = env_api_key
                if env_auth_file_default and not mc.auth_file:
                    mc.auth_file = env_auth_file_default

    config = AppConfig(
        schedule=ScheduleConfig(
            interval_minutes=int(schedule_data.get("interval_minutes", ScheduleConfig().interval_minutes)),
        ),
        sources=SourcesConfig(
            github_trending=GitHubTrendingConfig(
                enabled=bool(github_trending_data.get("enabled", GitHubTrendingConfig().enabled)),
                languages=_as_str_list(github_trending_data.get("languages"), GitHubTrendingConfig().languages),
                since=_parse_since(github_trending_data.get("since", GitHubTrendingConfig().since)),
            ),
            github_releases=GitHubReleasesConfig(
                enabled=bool(github_releases_data.get("enabled", GitHubReleasesConfig().enabled)),
                repos=_as_str_list(github_releases_data.get("repos"), GitHubReleasesConfig().repos),
            ),
            hackernews=HackerNewsConfig(
                enabled=bool(hackernews_data.get("enabled", HackerNewsConfig().enabled)),
                keywords=_as_str_list(hackernews_data.get("keywords"), HackerNewsConfig().keywords),
                min_score=int(hackernews_data.get("min_score", HackerNewsConfig().min_score)),
            ),
            reddit=RedditConfig(
                enabled=bool(reddit_data.get("enabled", RedditConfig().enabled)),
                subreddits=_as_str_list(reddit_data.get("subreddits"), RedditConfig().subreddits),
            ),
            web_search=WebSearchConfig(
                enabled=bool(web_search_data.get("enabled", WebSearchConfig().enabled)),
                queries=_as_str_list(web_search_data.get("queries"), WebSearchConfig().queries),
            ),
        ),
        ai=ai_config,
        report=ReportConfig(
            output_dir=str(report_data.get("output_dir", ReportConfig().output_dir)),
            format=str(report_data.get("format", ReportConfig().format)),
            keep_days=int(report_data.get("keep_days", ReportConfig().keep_days)),
        ),
    )

    display_order_raw = raw_data.get("display_order")
    if isinstance(display_order_raw, list):
        config.display_order = [str(x) for x in display_order_raw]

    return config
