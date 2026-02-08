## Context

HotPulse 是一个 Python 3.12 + FastAPI + Jinja2 的热点信息聚合系统，当前架构：

- **数据层**：5 个 adapter（GitHub Trending/Releases、HN、Reddit、Web Search），各自实现 `BaseAdapter.fetch() -> list[HotItem]`
- **AI 层**：`Commentator` 类统一处理评论和翻译，支持 Anthropic/OpenAI 双 SDK，批量处理（BATCH_SIZE=8）
- **存储层**：JSON 文件按日期归档（`reports/YYYY-MM-DD/HH-MM.json`），无数据库
- **前端层**：Jinja2 模板 + 原生 JS（var/function 风格），单 CSS 文件，无前端框架（可升级为 Vue）
- **配置层**：`config.yaml` → dataclass 层级解析，每个源有独立 config dataclass

关键约束：

- 个人本地工具，运行在 Windows 上，不是 SaaS
- 前端可引入 Vue.js（CDN 方式），用于管理日益复杂的交互逻辑
- LSP 对 httpx/anthropic/openai 的 import 报错可忽略（运行时正常）
- Anthropic SDK 的 base_url 不加 `/v1`，且需要 event_hooks 移除 Authorization 头

## Goals / Non-Goals

**Goals:**

- 将 HotPulse 从通用聚合器转型为 AI 编程工具生态的情报分析系统
- 提供 4 种 AI 分析能力：单次摘要、多选分析、单条深度解读、每周周报
- 建立仓库间关系图，支持依赖链联动分析
- 保持架构简洁，不过度工程化

**Non-Goals:**

- 不引入数据库（SQLite 等），继续使用 JSON 文件存储
- 不做用户认证/多用户支持
- 不做实时推送（WebSocket）
- 不做 PDF/邮件导出

## Decisions

### D1: LLM 调用架构——从 Commentator 拆分为三层

**决策**：将 `Commentator` 拆分为：

1. `LLMClient`（共享层）：封装 Anthropic/OpenAI 双 SDK 调用、客户端缓存、重试逻辑
2. `Commentator`（保留）：评论 + 翻译，调用 LLMClient
3. `Analyzer`（新增）：依赖链分析 + 多选专家评论 + 单条深度解读
4. `DigestGenerator`（新增）：单次抓取摘要 + 每周周报

**理由**：当前 `Commentator` 已有 306 行，再加 4 种新 LLM 调用会变成 god class。拆分后每个模块职责单一，prompt 独立维护。

**替代方案**：

- A) 全部塞进 Commentator → 600+ 行，难维护
- B) 每种分析一个文件 → 过度拆分，5 个文件共享大量逻辑

### D2: 依赖链分析——LLM 自动生成关系图 + 用户可编辑

**决策**：`config/repo_relationships.yaml` 由 LLM 自动生成和维护，用户可手动修改覆盖。

**关系图生命周期**：

1. **初始化**：首次运行时（或关系图文件不存在时），将所有监控仓库的名称 + GitHub 描述喂给 LLM，自动生成初始关系图
2. **增量更新**：每次抓取完成后，将新的 release notes 和 trending 项目喂给 LLM，判断是否需要新增/修改关系（如发现新的依赖、新的竞品等）
3. **用户覆盖**：关系图中每条关系支持 `user_locked: true` 标记，被锁定的关系不会被 LLM 自动修改
4. **前端入口**：提供关系图查看页面，用户可以查看、编辑、锁定/解锁关系

**关系图 schema**：

```yaml
version: 1
last_updated: "2026-02-08T12:00:00"
last_updated_by: "llm" # "llm" | "user"

repos:
  claude-code:
    full_name: "anthropics/claude-code"
    category: "core-tool"
    description: "Claude Code agentic coding tool"
  opencode:
    full_name: "anomalyco/opencode"
    category: "core-tool"
    description: "The open source coding agent"
  superpowers:
    full_name: "obra/superpowers"
    category: "ecosystem"
    description: "Agentic skills framework"

relations:
  - from: opencode
    to: claude-code
    type: depends_on # 直接依赖
    strength: 0.95
    reason: "opencode uses claude-code as underlying AI provider"
    user_locked: false # LLM 可自动更新
  - from: superpowers
    to: opencode
    type: ecosystem # 生态工具
    strength: 0.8
    reason: "superpowers provides skills for opencode"
    user_locked: false
  - from: aider
    to: cline
    type: competitive # 竞品
    strength: 0.7
    bidirectional: true
    reason: "both are AI coding assistants competing in same space"
    user_locked: false
  - from: everything-claude-code
    to: claude-code
    type: community # 社区资源
    strength: 0.6
    reason: "curates resources and configurations for claude-code"
    user_locked: false
```

关系类型：
| 类型 | 含义 | 分析行为 |
|------|------|----------|
| `depends_on` | A 直接依赖 B | B 更新时强烈建议 A 跟进升级 |
| `ecosystem` | A 是 B 的生态工具 | B 更新时 A 可能需要适配 |
| `competitive` | A 和 B 是竞品 | A 发布重大功能时关注 B 的响应 |
| `community` | A 是 B 的社区资源 | B 更新时 A 需要更新内容 |

**LLM 更新 prompt 策略**：分析时先从图中查找 1-2 跳受影响仓库，再将相关项目 + release notes 喂给 LLM。LLM 同时输出两部分：(1) 分析结果 (2) 关系图更新建议（新增/修改/删除关系）。更新建议自动应用到 YAML（除非 `user_locked: true`）。

**理由**：纯手动维护不现实，用户会忘记更新。LLM 自动维护 + 用户可锁定覆盖，兼顾自动化和可控性。

**替代方案**：

- A) 纯手动维护 → 维护成本高，容易过时
- B) 纯 LLM 推理（无持久化图）→ 每次分析都要重新推理关系，不稳定
- C) 解析各仓库的 package.json → 复杂度高，且很多关系不是代码依赖而是生态关系

### D3: 每周周报——两阶段生成 + 用户选择模型

**决策**：

1. **第一阶段（每日压缩）**：每次抓取时生成的 `fetch_summary` 已经是当次的压缩摘要
2. **第二阶段（周度综合）**：收集过去 7 天所有报告的 `fetch_summary` + 重大 release 原文，喂给 LLM 生成周报

**模型选择**：摘要和周报生成时，前端提供模型选择器（复用现有的模型下拉框组件）。用户可以选择更强的模型（如 opus 4.6）来生成高质量摘要/周报。默认使用 `default_model`。

**Token 预算控制**：

- 每日 fetch_summary 约 200-500 字 → 7 天约 1500-3500 字
- 补充重大 release 原文（仅 major version bump 或 star > 1000 的 trending）→ 约 2000 字
- 总输入约 5000 字 ≈ 2500 token，在单次 LLM 调用的安全范围内
- 输出 max_tokens: 4000（周报需要详细内容）

**理由**：直接喂一周 50-100 条原始数据会爆 token。两阶段利用已有的 fetch_summary 作为中间层，大幅降低输入量。

**替代方案**：

- A) 先过滤再喂 → 可能遗漏重要但不显眼的更新
- B) 全量喂给大 context 模型 → 成本高，且 haiku 的 context 有限

### D4: GitHub Trending 多维度——三次独立抓取，不限语言

**决策**：将 `since` 配置从单值改为列表 `["daily", "weekly", "monthly"]`。adapter 对每个维度独立抓取，结果标记维度标签。前端按维度分组展示（三个子 section）。`languages` 默认设为空列表 `[]`，抓取全语言 trending。

**实现方式**：

- `GitHubTrendingConfig.since` 类型从 `str` 改为 `list[str]`，默认 `["daily", "weekly", "monthly"]`
- `GitHubTrendingConfig.languages` 默认改为 `[]`（不限语言）
- adapter 的 `fetch()` 对每个维度构建 URL，使用 asyncio.Semaphore(2) 限制并发为 2，每次请求前加 random.uniform(0.5, 1.0) 秒 jitter 延迟
- 3 个维度 × 1 次（全语言）= 3 次请求
- `HotItem` 新增 `dimension: str` 字段标记来源维度（"daily"/"weekly"/"monthly"）
- 每个维度按增量 star 降序排列，取 top 10
- 前端将 `github_trending` 拆为三个子 section：`Trending (Today)` / `Trending (This Week)` / `Trending (This Month)`

**理由**：用户关心的是 AI 生态整体趋势，与具体编程语言无关。不限语言 + 三维度覆盖最全面，且请求量仅 3 次。

### D5: GitHub Releases 完整 notes——新增 release_notes 字段

**决策**：

- `HotItem` 新增 `release_notes: str = ""` 字段，存储完整的 release body（保留 markdown 格式）
- `summary` 字段继续存储截断版（用于卡片预览）
- 前端卡片默认显示 summary，点击"展开"查看完整 release_notes
- release_notes 支持翻译（翻译结果存入 `translations[model_id]["release_notes_zh"]`）

**理由**：当前截断到 300 字符丢失了关键信息。新增独立字段避免破坏现有 summary 的用途。

### D6: 单次抓取摘要——Report 顶层字段

**决策**：在 `Report` dataclass 新增：

```python
fetch_summary: str = ""           # 中文概述文本
fetch_summary_model: str = ""     # 生成摘要的模型 ID
fetch_summary_ts: str = ""        # 生成时间
```

摘要存储在 JSON 报告的顶层，与报告自包含。前端在页面最顶部（action bar 下方）展示摘要区域。

**理由**：嵌入 JSON 报告保持每次抓取的自包含性，不引入额外文件管理。

### D7: 前端架构——引入 Vue.js（CDN）+ 模态框/内联混合

**决策**：前端从原生 JS 升级为 Vue.js（通过 CDN 引入，不需要构建工具）。利用 Vue 的响应式系统管理日益复杂的交互状态（checkbox 多选、模态框、动态摘要、模型选择等）。

**引入方式**：

- 通过 `<script src="https://unpkg.com/vue@3/dist/vue.global.prod.js">` CDN 引入
- Jinja2 仍负责服务端渲染初始 HTML，Vue 接管客户端交互
- Jinja2 的 `{{ }}` 和 Vue 的 `{{ }}` 冲突，使用 Vue 的 `delimiters: ['${', '}']` 或 `v-text` 指令避免

**展示方式**：
| 功能 | 展示方式 | 理由 |
|------|----------|------|
| 单次摘要 | 页面顶部固定区域 | 全局信息，需要醒目 |
| 多选分析 | 模态框（modal） | 跨卡片内容，不属于任何单张卡片 |
| 深度解读 | 卡片内展开面板 | 属于单张卡片的扩展信息 |
| 每周周报 | 独立页面 `/weekly` | 内容量大，需要独立空间 |
| 关系图查看/编辑 | 独立页面 `/relationships` | 配置管理，独立于内容浏览 |

**理由**：新增 checkbox 多选状态管理、模态框控制、动态内容更新等交互，原生 JS 会变得难以维护。Vue CDN 方式零构建成本，渐进式增强。

### D8: 仓库列表——初始监控范围

**决策**：GitHub Releases 初始监控以下仓库：

| 仓库                              | 分类     |
| --------------------------------- | -------- |
| `anthropics/claude-code`          | 核心工具 |
| `anomalyco/opencode`              | 核心工具 |
| `openai/codex`                    | 核心工具 |
| `openclaw/openclaw`               | 核心工具 |
| `code-yeongyu/oh-my-opencode`     | 生态     |
| `obra/superpowers`                | 生态     |
| `Fission-AI/OpenSpec`             | 生态     |
| `affaan-m/everything-claude-code` | 社区     |
| `Aider-AI/aider`                  | 竞品     |
| `cline/cline`                     | 竞品     |
| `continuedev/continue`            | 竞品     |
| `cursor/cursor`                   | 竞品     |
| `stackblitz-labs/bolt.diy`        | 竞品     |
| `langchain-ai/langchain`          | 依赖     |
| `openai/openai-python`            | 依赖     |
| `oven-sh/bun`                     | 依赖     |

**理由**：覆盖 Claude Code 生态核心 + 主要竞品 + 关键依赖。用户可随时在 config.yaml 增减。

## Risks / Trade-offs

### R1: 关系图 LLM 自动更新质量

**风险**：LLM 自动生成/更新的关系可能不准确，产生幻觉关系或遗漏真实关系。
**缓解**：(1) 每条关系附带 `reason` 字段，用户可审查 LLM 的推理依据。(2) `user_locked` 机制让用户锁定确认过的关系，防止 LLM 误改。(3) 关系图只影响分析深度，不影响基础功能。

### R2: LLM 调用成本增加

**风险**：新增 4 种 LLM 调用（摘要、多选分析、深度解读、周报），API 费用增加。
**缓解**：摘要和周报是按需触发（按钮点击），不是自动执行。深度解读和多选分析也是用户主动触发。默认使用 haiku（便宜）。

### R3: GitHub Trending HTML 抓取脆弱性

**风险**：三维度抓取意味着 3 次请求（全语言），GitHub 可能限流。
**缓解**：请求间加随机延迟（0.5-1s）。trending 页面是公开页面，限流阈值较高。3 次请求远低于之前 9 次（3 维度 × 3 语言）的方案。

### R4: 完整 release notes 导致 JSON 文件膨胀

**风险**：不再截断 release notes，某些仓库的 changelog 可能很长（数千字），JSON 文件体积增大。
**缓解**：release notes 字段独立存储，不影响 summary 的卡片预览。JSON 文件仍是文本，压缩比高。个人工具磁盘空间不是瓶颈。

### R5: 周报质量依赖每日摘要质量

**风险**：两阶段生成中，如果每日 fetch_summary 质量差（遗漏关键信息），周报也会受影响。
**缓解**：周报生成时除了 fetch_summary，还会补充重大 release 的原文作为补充输入。

### R6: 前端复杂度增加

**风险**：引入 Vue.js 后，需要处理 Jinja2 和 Vue 模板语法冲突，且团队需要适应 Vue 开发模式。
**缓解**：Vue CDN 方式无构建步骤，渐进式引入。使用 `v-text`/`v-html` 指令避免 `{{ }}` 冲突。现有 Jinja2 模板可逐步迁移，不需要一次性重写。
