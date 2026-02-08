## Why

HotPulse 当前是一个通用热点聚合器，但用户的核心关注点是 **Claude Code / AI 编程工具生态**。现有问题：

1. HackerNews、Reddit 噪音多，真正关心的是 GitHub 生态的 release 和趋势
2. GitHub Releases 只监控 5 个仓库，且 release notes 被截断到 300 字符，丢失关键信息
3. GitHub Trending 不支持同时查看 daily/weekly/monthly，且无 star 数过滤，低质量项目干扰阅读
4. 缺乏 AI 驱动的深度分析能力——无法一键概述本次抓取、无法分析项目间联动关系、无法对感兴趣的内容深入了解
5. 无法多选条目进行跨项目的专家级分析
6. 无每周汇总，错过一周内的重要趋势和联动更新

## What Changes

### 数据源调整

- 所有数据源的 `enabled` 字段保留，HackerNews 和 Reddit 默认设为 `enabled: false`
- GitHub Releases 扩展监控仓库至 ~15 个（claude-code、opencode、superpowers、codex、aider、cline 等 AI 编程工具生态核心仓库）
- GitHub Releases 保留完整 release notes（不再截断），支持翻译
- GitHub Releases 在页面中置顶展示（排在其他数据源之前）
- GitHub Trending 同时抓取 daily/weekly/monthly 三个时间维度，不限语言，每个维度只展示 top 10（按增量 star 排序）

### 新增 AI 分析能力

- **单次抓取摘要**：新增按钮，调用 LLM 生成本次抓取的中文概述（类似"Claude Opus 4.6 重磅发布"），重大更新置顶提醒，标注联动影响
- **多选专家评论**：卡片加 checkbox，选中多条后点击按钮，LLM 以专家视角分析：更新影响、建议关注什么、相关项目联动
- **单条深度解读**：每张卡片加"深入了解"按钮，LLM 输出 6 维度分析（是什么、核心亮点、对你的影响、生态关联、升级建议、相关资源）
- **依赖链分析**：LLM 自动生成并维护仓库间关系图（depends_on/ecosystem/competitive/community），用户可编辑锁定，分析更新时自动识别联动影响，给出是否建议立刻升级的建议
- **每周周报**：汇总一周内所有 GitHub release + trending 数据，两阶段生成（每日压缩 → 周度综合），分析项目间联动和趋势，给出建议

### 架构重构

- 将 `Commentator` 拆分：抽取共享 `LLMClient`，新增 `Analyzer`（依赖链 + 多选专家评论 + 单条深度解读）和 `DigestGenerator`（单次摘要 + 每周周报）
- 新增 `config/repo_relationships.yaml` 维护仓库间关系图

## Capabilities

### New Capabilities

- `source-config`: 数据源开关控制、HN/Reddit 默认关闭、Releases 置顶展示顺序
- `trending-multi-dimension`: GitHub Trending 同时支持 daily/weekly/monthly 三维度，top 10 过滤
- `releases-expansion`: GitHub Releases 扩展仓库列表、完整 release notes、翻译支持
- `fetch-summary`: 单次抓取后一键生成中文概述，重大更新置顶提醒
- `multi-select-analysis`: 多选条目 + LLM 专家级跨项目分析
- `deep-dive`: 单条内容 6 维度深度解读（是什么、亮点、影响、关联、建议、资源）
- `dependency-chain`: LLM 自动生成/维护仓库关系图 + 用户可编辑锁定 + 联动影响分析 + 升级建议
- `weekly-digest`: 每周周报，汇总 release + trending，分析联动趋势
- `llm-refactor`: Commentator 拆分为 LLMClient + Analyzer + DigestGenerator

### Modified Capabilities

（无已有 specs，全部为新建）

## Impact

### 代码变更

- `src/commentator.py` → 拆分为 `src/llm_client.py` + `src/commentator.py`（保留评论/翻译）+ `src/analyzer.py` + `src/digest.py`
- `src/adapters/github_trending.py` → 支持多维度抓取 + top 10 过滤
- `src/adapters/github_releases.py` → 扩展仓库列表 + 完整 release notes
- `src/models.py` → HotItem 新增字段（deep_dives、release_notes、dimension 等），Report 新增 fetch_summary、analyses 字段
- `src/engine.py` → 抓取流程调整（Releases 置顶、摘要生成）
- `src/app.py` → 新增 API 端点（/api/analyze、/api/deep-dive、/api/fetch-summary、/api/weekly-digest）
- `src/templates/index.html` → checkbox 多选、深入了解按钮、摘要展示区、周报页面入口
- `config.yaml` → 仓库列表扩展、trending 多维度配置、数据源开关调整
- 新增 `config/repo_relationships.yaml` → 仓库关系图

### API 新增

| 方法 | 路径                 | 说明                   |
| ---- | -------------------- | ---------------------- |
| POST | `/api/fetch-summary` | 生成本次抓取的中文概述 |
| POST | `/api/analyze`       | 多选条目专家分析       |
| POST | `/api/deep-dive`     | 单条深度解读           |
| GET  | `/api/weekly-digest` | 获取/生成每周周报      |

### 依赖

- 无新外部依赖（继续使用 httpx + Anthropic/OpenAI SDK）
- 新增配置文件 `config/repo_relationships.yaml`
