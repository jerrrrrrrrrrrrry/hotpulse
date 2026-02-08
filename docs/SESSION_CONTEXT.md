# HotPulse 项目上下文文档

> 新会话第一条消息粘贴此文件内容，或说："读 `hotpulse/docs/SESSION_CONTEXT.md`，继续工作"

---

## 1. 项目概述

**HotPulse（热点脉搏）** — 可配置的热点信息聚合系统。

- **位置**: `F:\claude\hotpulse`
- **技术栈**: Python 3.12 + FastAPI + Jinja2 + httpx + APScheduler + Anthropic/OpenAI SDK
- **Python 路径**: `C:\Users\63220\AppData\Local\Programs\Python\Python312\python.exe`
- **启动**: `cd F:\claude\hotpulse && python run.py` → http://0.0.0.0:8080
- **平台**: Windows，开发工具 opencode (Claude Code)

## 2. 功能清单

| 功能                 | 状态    | 说明                                                       |
| -------------------- | ------- | ---------------------------------------------------------- |
| 5 数据源抓取         | ✅ 完成 | GitHub Trending/Releases, HN, Reddit, Web Search           |
| 定时/手动抓取        | ✅ 完成 | APScheduler + 页面按钮                                     |
| Markdown + JSON 报告 | ✅ 完成 | 自动生成，按日期归档                                       |
| 多模型 AI 评论       | ✅ 完成 | 多模型共存不覆盖，追加式                                   |
| 多模型翻译           | ✅ 完成 | 中英双语标题+中文摘要，历史翻译可展开                      |
| 自动批量翻译         | ✅ 完成 | 抓取时自动用默认模型翻译所有条目（批量，每8条一次LLM调用） |
| Web 卡片式浏览       | ✅ 完成 | 筛选、搜索、模型选择器                                     |
| 左侧分类导航         | ✅ 完成 | sticky 侧边栏，滚动高亮，点击平滑跳转，960px以下隐藏       |
| 历史报告浏览         | ✅ 完成 | /history 页面                                              |
| Anthropic SDK 兼容   | ✅ 完成 | claude-yunyi 代理                                          |
| OpenAI SDK 兼容      | ✅ 完成 | 代码已支持，config 中已注释待启用                          |

## 3. 文件结构

```
F:\claude\hotpulse\
├── run.py                    # 启动入口 (uvicorn, port 8080)
├── config.yaml               # 完整配置（中文注释）
├── requirements.txt           # 依赖
├── static/
│   └── style.css             # 全局样式（含多模型 + 侧边导航样式）
├── reports/                   # 报告输出目录（按日期/时间）
│   └── 2026-02-07/
│       ├── 04-46.json
│       └── 04-46.md
├── docs/
│   └── SESSION_CONTEXT.md    # 本文件 — 项目上下文迁移文档
└── src/
    ├── __init__.py
    ├── app.py                # FastAPI 应用 + 所有 API 路由
    ├── config.py             # 配置加载（dataclass + YAML 解析）
    ├── models.py             # 数据模型（HotItem, FetchResult, Report）
    ├── engine.py             # 抓取引擎（协调 adapter + commentator + reporter）
    ├── commentator.py        # AI 评论/翻译（多模型，Anthropic/OpenAI 双 SDK）
    ├── reporter.py           # 报告生成（Markdown + JSON，多模型评论/翻译渲染）
    ├── scheduler.py          # APScheduler 定时调度
    ├── adapters/
    │   ├── __init__.py       # 适配器注册表 + get_enabled_adapters()
    │   ├── base.py           # BaseAdapter 抽象基类
    │   ├── github_trending.py
    │   ├── github_releases.py
    │   ├── hackernews.py
    │   ├── reddit.py
    │   └── web_search.py
    └── templates/
        ├── base.html         # 基础模板（navbar + footer）
        ├── index.html        # 首页（卡片 + 多模型 UI + 侧边导航 + JS）
        └── history.html      # 历史报告列表
```

## 4. 核心数据结构

```python
# models.py
@dataclass
class HotItem:
    title: str; url: str; source: str; timestamp: str
    summary: str = ""
    stars: int | None = None; score: int | None = None; language: str | None = None
    # Legacy 字段（向后兼容）
    ai_comment: str = ""; title_zh: str = ""; summary_zh: str = ""
    # 多模型字段
    ai_comments: dict = {}    # {"claude-haiku": "评论", "claude-sonnet": "评论"}
    translations: dict = {}   # {"claude-haiku": {"title_zh": "...", "summary_zh": "..."}}

# config.py
@dataclass
class LLMModelConfig:
    id: str; name: str; api_type: str  # "anthropic" | "openai"
    base_url: str; api_key: str; model: str

@dataclass
class AIConfig:
    enabled: bool; default_model: str; prompt: str
    models: list[LLMModelConfig]
```

## 5. API 路由

| 方法 | 路径                     | 说明                                                 |
| ---- | ------------------------ | ---------------------------------------------------- |
| GET  | `/`                      | 首页，展示最新报告                                   |
| GET  | `/history`               | 历史报告列表                                         |
| GET  | `/history/{date}/{time}` | 查看指定报告                                         |
| POST | `/fetch`                 | 手动触发抓取（302 重定向）                           |
| GET  | `/api/status`            | 系统状态                                             |
| GET  | `/api/models`            | 可用模型列表                                         |
| POST | `/api/translate`         | 翻译单条（body: source, index, json_path, model_id） |
| POST | `/api/comment`           | 评论单条（body: source, index, json_path, model_id） |

## 6. 当前模型配置

| ID            | 名称              | 类型      | 状态                        |
| ------------- | ----------------- | --------- | --------------------------- |
| claude-haiku  | Claude Haiku 4.5  | anthropic | ✅ 默认模型                 |
| claude-sonnet | Claude Sonnet 4.5 | anthropic | ✅ 启用                     |
| gpt-4o        | GPT-4o            | openai    | 🔒 已配置未启用（注释状态） |
| gpt-4o-mini   | GPT-4o Mini       | openai    | 🔒 已配置未启用（注释状态） |

**API 来源**:

- Anthropic: opencode claude-yunyi provider (`https://yunyi.rdzhvip.com/claude`, key: `YOUR_API_KEY_HERE`)
- OpenAI: opencode auth.json OAuth token（`C:\Users\63220\.local\share\opencode\auth.json`，token 有过期时间）

## 7. 已知坑点（MUST NOT DO）

| 坑                                  | 说明                                                                                     |
| ----------------------------------- | ---------------------------------------------------------------------------------------- |
| Anthropic base_url 不加 `/v1`       | Python SDK 自动添加，否则变成 `/v1/v1/messages`                                          |
| `ANTHROPIC_AUTH_TOKEN` 环境变量干扰 | SDK 会自动注入 Authorization 头导致 401，已通过 httpx event_hooks 移除                   |
| Windows 路径反斜杠                  | `json_path` 传到 JS 时 `\2` `\0` 被转义，已在 app.py 4 处统一 `.replace("\\", "/")`      |
| 不要用 Windows Store 的 python      | exit code 49，必须用 `C:\Users\63220\AppData\Local\Programs\Python\Python312\python.exe` |
| LSP import 报错可忽略               | httpx/openai/anthropic/fastapi 装在 Python312 下，LSP 找不到但运行时正常                 |
| 翻译和评论不要覆盖                  | 多模型结果共存，追加式存储在 dict 中                                                     |
| 不要用前端框架                      | 纯 Jinja2 + inline JS（var, function, 字符串拼接）+ 单 CSS 文件                          |
| GitHub 仓库名不翻译                 | 翻译 prompt 已明确：`owner/repo-name` 格式保持原样                                       |

## 8. commentator.py 关键设计

```python
# Anthropic SDK 创建客户端时必须用 event_hooks 移除 Authorization 头
async def _strip_authorization(request: httpx.Request):
    if "authorization" in request.headers:
        del request.headers["authorization"]

http_client = httpx.AsyncClient(event_hooks={"request": [_strip_authorization]})
client = AsyncAnthropic(base_url=..., api_key=..., http_client=http_client)
```

- 客户端 lazy-init，按 model_id 缓存在 `self._clients`
- `_call_llm()` 统一调用，自动适配 Anthropic Messages API / OpenAI Chat Completions API
- 评论批量处理（BATCH_SIZE=8），翻译也批量处理（BATCH_SIZE=8）
- `comment_items()` → 批量评论，结果写入 `item.ai_comments[model_id]`
- `translate_items()` → 批量翻译，结果写入 `item.translations[model_id]`
- `translate_item()` → 单条翻译（前端按钮触发）
- 同时同步 legacy 字段（ai_comment, title_zh, summary_zh）

## 9. engine.py 抓取流程

```
run() 执行顺序:
1. 并发抓取所有启用的数据源 (asyncio.gather)
2. AI 评论 (commentator.comment_items) — 用默认模型
3. AI 翻译 (commentator.translate_items) — 用默认模型，生成中文标题+摘要
4. 保存报告 (reporter.save) — JSON + Markdown
5. 清理过期报告 (reporter.cleanup_old)
```

## 10. 前端关键逻辑

### 页面布局

- `page-layout`: flex 容器，左侧 `side-nav` + 右侧 `main-content`
- 侧边导航 sticky 定位（top: 72px），显示数据源分类 + 条目数量
- 滚动时自动高亮当前分类，点击平滑滚动到对应 section
- 960px 以下隐藏侧边栏

### JS 功能

- 页面加载时 `fetch('/api/models')` 填充所有 `.model-select` 下拉框
- 翻译/评论按钮读取同卡片的 `.model-select` 值作为 `model_id`
- 结果动态追加到 DOM（不刷新页面）
- 翻译历史 >1 条时显示展开/折叠按钮
- 筛选（checkbox per source）和搜索（标题文本匹配）独立工作
- 侧边导航滚动监听 + 平滑滚动跳转

## 11. 可能的后续迭代方向

- [ ] 暗色模式
- [ ] 数据源去重（跨源相同 URL）
- [ ] 评论质量评分/排序
- [ ] WebSocket 实时推送抓取进度
- [ ] 导出功能（PDF/邮件）
- [ ] 更多数据源（Twitter/X, ArXiv, Product Hunt）
- [ ] 用户认证（多用户配置隔离）
- [ ] 一键批量评论当前页所有条目（指定模型）
