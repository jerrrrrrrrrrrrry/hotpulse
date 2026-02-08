## 1. 基础重构：LLMClient 抽取

- [x] 1.1 创建 `src/llm_client.py`，从 `commentator.py` 抽取：双 SDK 客户端创建、客户端缓存（`_clients` dict）、`_call_llm()` 统一接口、Anthropic Authorization header stripping event_hook
- [x] 1.2 LLMClient 暴露 `async call(model_id, system_prompt, user_message, max_tokens) -> str` 方法，内部处理模型配置查找、客户端初始化、API 类型路由
- [x] 1.3 重构 `commentator.py`：移除自有客户端管理逻辑，改为接收 LLMClient 实例（构造函数注入），保留 comment_items/translate_items/translate_item/get_available_models 和批处理逻辑
- [x] 1.4 更新 `app.py`：实例化 LLMClient 一次，传给 Commentator
- [x] 1.5 验证：现有评论和翻译 API（/api/comment、/api/translate）行为不变，无回归

## 2. 数据模型扩展

- [x] 2.1 `models.py` HotItem 新增字段：`release_notes: str = ""`（完整 release body）、`dimension: str = ""`（trending 时间维度）、`deep_dives: dict = field(default_factory=dict)`（深度解读结果，按 model_id 索引）
- [x] 2.2 `models.py` HotItem 更新 `from_dict()` 和 `to_dict()`：序列化/反序列化新字段，向后兼容（缺失字段用默认值）
- [x] 2.3 `models.py` Report 新增字段：`fetch_summary: str = ""`、`fetch_summary_model: str = ""`、`fetch_summary_ts: str = ""`、`analyses: list = field(default_factory=list)`（多选分析结果列表）
- [x] 2.4 `models.py` Report 更新 `from_dict()` 和 `to_dict()`：序列化/反序列化新字段
- [x] 2.5 `reporter.py` 更新：确保 save/load 正确处理新字段

## 3. 数据源配置调整

- [x] 3.1 `config.yaml`：将 hackernews 和 reddit 的 `enabled` 改为 `false`
- [x] 3.2 `config.yaml`：github_trending 的 `since` 改为列表 `["daily", "weekly", "monthly"]`，`languages` 改为 `[]`（不限语言）
- [x] 3.3 `config.py` GitHubTrendingConfig：`since` 类型从 `str` 改为 `list`，默认 `["daily", "weekly", "monthly"]`；`languages` 默认改为 `[]`；`load_config()` 解析逻辑适配（兼容旧的单字符串 since 值）
- [x] 3.4 `config.yaml`：github_releases 的 repos 列表扩展至 ~16 个仓库（anthropics/claude-code, anomalyco/opencode, openai/codex, openclaw/openclaw, code-yeongyu/oh-my-opencode, obra/superpowers, Fission-AI/OpenSpec, affaan-m/everything-claude-code, Aider-AI/aider, cline/cline, continuedev/continue, cursor/cursor, stackblitz-labs/bolt.diy, langchain-ai/langchain, openai/openai-python, oven-sh/bun）
- [x] 3.5 `config.yaml` + `config.py`：新增 `display_order` 配置项（列表），定义数据源在前端的展示顺序，默认 `["github_releases", "github_trending_daily", "github_trending_weekly", "github_trending_monthly", "web_search", "hackernews", "reddit"]`。engine.py 和前端按此顺序排列 sections

## 4. GitHub Trending 多维度适配

- [x] 4.1 `github_trending.py`：重构 `fetch()` 方法，遍历 `config.since` 列表（兼容单字符串），使用 asyncio.Semaphore(2) 限制并发为 2，每次请求前加 random.uniform(0.5, 1.0) 秒 jitter 延迟
- [x] 4.2 `github_trending.py`：languages 为空时抓取全语言 trending 页面（`/trending?since=daily`），非空时按语言分别抓取
- [x] 4.3 `github_trending.py`：为每个 HotItem 设置 `dimension` 字段（"daily"/"weekly"/"monthly"）
- [x] 4.4 `github_trending.py`：每个维度按增量 star 降序排列，取 top 10
- [x] 4.5 验证：三个维度各返回最多 10 条结果，dimension 字段正确标记，请求间有延迟

## 5. GitHub Releases 完整日志

- [x] 5.1 `github_releases.py`：保留完整 release body 到 `HotItem.release_notes`（保留 markdown 格式），`summary` 继续存截断版（300 字符，去 markdown）
- [x] 5.2 `github_releases.py`：确保 `_strip_markdown()` 只用于 summary，不影响 release_notes
- [x] 5.3 验证：抓取后 JSON 报告中 release_notes 包含完整内容，summary 为截断预览

## 6. 引擎层调整

- [x] 6.1 `engine.py`：重构为依赖注入——构造函数接收 Commentator、Analyzer、RelationshipManager 实例（由 app.py 统一创建传入），移除 Engine 内部自建 Commentator 的逻辑。调整 FetchResult 排序逻辑，按 config.display_order 排列，确保 github_releases 排在最前
- [x] 6.2 `engine.py`：github_trending adapter 返回的结果按 dimension 拆分为三个独立的 FetchResult，source 分别标记为 `"github_trending_daily"`、`"github_trending_weekly"`、`"github_trending_monthly"`。前端、侧边导航、筛选器均按这三个独立 source 处理
- [x] 6.3 验证：报告中 Releases 在最前，Trending 按三个维度分组

## 7. 前端基础架构：引入 Vue.js

- [x] 7.1 `base.html`：通过 CDN 引入 Vue 3（`<script src="https://unpkg.com/vue@3/dist/vue.global.prod.js">`）
- [x] 7.2 `index.html`：将现有 JS 逻辑迁移到 Vue app 实例，处理 Jinja2 `{{ }}` 与 Vue 模板语法冲突（使用 `delimiters: ['${', '}']` 或 `v-text`）
- [x] 7.3 `index.html`：Vue data 中管理：selectedItems（多选状态）、showModal（模态框控制）、fetchSummary（摘要数据）、models（模型列表）
- [x] 7.4 `style.css`：新增样式：摘要卡片（.summary-card）、模态框（.modal-overlay, .modal-content）、checkbox（.item-checkbox）、深度解读面板（.deep-dive-panel）、浮动工具栏（.floating-toolbar）
- [x] 7.5 验证：现有功能（筛选、搜索、翻译、评论、侧边导航）在 Vue 迁移后正常工作

## 8. 前端：数据源展示调整

- [x] 8.1 `index.html`：Releases section 置顶展示（排在所有 source section 之前）
- [x] 8.2 `index.html`：Trending 拆为三个子 section（Today / This Week / This Month），侧边导航对应三个子条目
- [x] 8.3 `index.html`：Release 卡片新增"展开完整日志"按钮，点击展开/折叠 release_notes 内容（markdown 渲染）
- [x] 8.4 `index.html`：source filter checkboxes 只显示已启用的数据源
- [x] 8.5 验证：页面布局正确，Releases 在顶部，Trending 三维度分组，展开/折叠正常

## 9. 新增模块：Analyzer

- [x] 9.1 创建 `src/analyzer.py`，Analyzer 类接收 LLMClient + AIConfig + RelationshipManager 作为构造函数参数
- [x] 9.2 实现 `deep_dive(item, model_id) -> str`：构建 6 维度 prompt（是什么、亮点、影响、关联、建议、资源），从 RelationshipManager 获取该仓库的 1-2 跳关联项目注入 prompt，调用 LLMClient，返回分析文本
- [x] 9.3 实现 `analyze_items(items, model_id) -> str`：构建多条目专家分析 prompt（影响分析、依赖链效应、关注建议、升级建议、相关项目），从 RelationshipManager 获取所有相关仓库的关系上下文，调用 LLMClient，返回分析文本
- [x] 9.4 实现 `dependency_chain_analysis(trigger_item, model_id) -> str`：当某个仓库有重大更新时，从 RelationshipManager 查找所有受影响的关联仓库（1-2 跳），构建联动影响分析 prompt（哪些项目受影响、影响程度、是否建议立刻升级），调用 LLMClient。此方法在 fetch-summary 和 deep-dive 中被内部调用以丰富分析内容
- [x] 9.5 实现 `update_relationships(items, model_id) -> dict`：将新 release notes 喂给 LLM，输出关系图更新建议（新增/修改/删除），通过 RelationshipManager 应用（跳过 user_locked），返回更新后的图

## 10. 新增模块：DigestGenerator

- [x] 10.1 创建 `src/digest.py`，DigestGenerator 类接收 LLMClient + AIConfig 作为构造函数参数
- [x] 10.2 实现 `generate_fetch_summary(report, model_id) -> str`：收集报告中所有条目，格式化为结构化输入，prompt 要求生成标题式中文概述 + 重大更新置顶 + 联动影响标注，调用 LLMClient
- [x] 10.3 实现 `generate_weekly_digest(reports, model_id) -> str`：两阶段——收集 7 天内所有报告的 fetch_summary + 重大 release 原文（major version bump 或 star > 1000），prompt 要求生成周度综合分析（重大发布、依赖链更新、趋势、建议），控制输入在 ~5000 字以内

## 11. 依赖关系图管理

- [x] 11.1 创建 `config/repo_relationships.yaml` 初始模板（version、repos、relations 结构，空内容）
- [x] 11.2 创建 `src/relationship_manager.py`：加载/保存 YAML、内存缓存、查询 1-2 跳邻居、应用 LLM 更新建议（跳过 user_locked）
- [x] 11.3 实现首次运行自动生成：当 YAML 文件不存在或 repos 为空时，根据 config.yaml 中的 releases repos 列表 + GitHub 描述调用 LLM 生成初始关系图
- [x] 11.4 `engine.py`：抓取完成后调用 `analyzer.update_relationships()` 更新关系图
- [x] 11.5 验证：首次运行生成关系图，后续抓取增量更新，user_locked 关系不被修改

## 12. 后端 API 端点

- [x] 12.1 `app.py`：统一实例化 LLMClient → Commentator、Analyzer、DigestGenerator、RelationshipManager，传入 Engine（依赖注入）
- [x] 12.2 `app.py`：新增 `POST /api/fetch-summary`（body: {json_path, model_id}）→ 调用 DigestGenerator.generate_fetch_summary()，结果写入报告 JSON 顶层字段，返回摘要文本
- [x] 12.3 `app.py`：新增 `POST /api/deep-dive`（body: {source, index, json_path, model_id}）→ 调用 Analyzer.deep_dive()，结果写入 item.deep_dives[model_id]，持久化到 JSON
- [x] 12.4 `app.py`：新增 `POST /api/analyze`（body: {items: [{source, index}, ...], json_path, model_id}）→ 调用 Analyzer.analyze_items()，结果追加到 report.analyses 列表，持久化到 JSON，返回分析文本
- [x] 12.5 `app.py`：新增 `GET /api/weekly-digest?model_id=xxx`→ 调用 DigestGenerator.generate_weekly_digest()，结果存为 `reports/weekly/YYYY-WNN.json`，返回周报内容。若过去 7 天无报告，返回 HTTP 404 + `{"error": "过去7天内没有抓取报告，无法生成周报"}` 且不生成空周报文件
- [x] 12.6 `app.py`：新增 `GET /api/relationships` → 返回关系图 JSON
- [x] 12.7 `app.py`：新增 `PUT /api/relationships` → 接收前端编辑的关系图更新，保存到 YAML
- [x] 12.8 验证：所有新端点返回正确响应，数据正确持久化

## 13. 前端：单次抓取摘要

- [x] 13.1 `index.html`：action bar 区域新增"生成概述"按钮 + 模型选择器
- [x] 13.2 `index.html`：页面顶部（action bar 下方）新增摘要展示区域（.summary-card），视觉上与普通卡片区分（高亮边框、图标）
- [x] 13.3 `index.html`：Vue 方法 generateSummary()：调用 /api/fetch-summary，显示 loading 状态，成功后渲染摘要
- [x] 13.4 `index.html`：页面加载时如果报告已有 fetch_summary，直接展示（无需点击按钮）
- [x] 13.5 `index.html`：支持用不同模型重新生成（覆盖之前的摘要）

## 14. 前端：多选专家分析

- [x] 14.1 `index.html`：每张卡片左上角新增 checkbox（.item-checkbox），绑定 Vue selectedItems 数组
- [x] 14.2 `index.html`：页面底部新增浮动工具栏（.floating-toolbar），显示已选数量 + "专家分析"按钮 + 模型选择器 + "全选/取消全选"按钮，仅在有选中项时显示
- [x] 14.3 `index.html`：Vue 方法 analyzeSelected()：收集选中项的 source+index，调用 /api/analyze，显示 loading
- [x] 14.4 `index.html`：分析结果在模态框（.modal-overlay + .modal-content）中展示，支持 markdown 渲染
- [x] 14.5 `index.html`：模态框支持关闭，历史分析结果可从报告中重新查看

## 15. 前端：单条深度解读

- [x] 15.1 `index.html`：每张卡片新增"深入了解"按钮（在 model-actions 区域）
- [x] 15.2 `index.html`：Vue 方法 deepDive()：调用 /api/deep-dive，显示 loading 状态
- [x] 15.3 `index.html`：结果在卡片内展开面板（.deep-dive-panel）中展示，6 个维度带 emoji 标题，支持折叠
- [x] 15.4 `index.html`：如果该 item+model 已有缓存结果（deep_dives[model_id]），直接展示不重新调用
- [x] 15.5 `index.html`：支持切换模型重新生成（每个模型的结果独立存储）

## 16. 前端：每周周报页面

- [x] 16.1 创建 `src/templates/weekly.html`：继承 base.html，展示周报内容 + 模型选择器 + "生成周报"按钮
- [x] 16.2 `weekly.html`：显示历史周报列表（从 reports/weekly/ 目录读取）
- [x] 16.3 `weekly.html`：Vue 方法 generateDigest()：调用 /api/weekly-digest，显示 loading，成功后渲染周报
- [x] 16.4 `base.html`：navbar 新增"周报"链接指向 /weekly
- [x] 16.5 `app.py`：新增 `GET /weekly` 路由，渲染 weekly.html 模板
- [x] 16.6 验证：周报页面正常加载，生成/查看历史周报功能正常

## 17. 前端：关系图管理页面

- [x] 17.1 创建 `src/templates/relationships.html`：继承 base.html，展示仓库列表和关系列表
- [x] 17.2 `relationships.html`：Vue 驱动的关系编辑界面——查看所有 repos 和 relations，编辑关系属性（type、strength），锁定/解锁关系，新增/删除关系
- [x] 17.3 `relationships.html`：Vue 方法 saveRelationships()：调用 PUT /api/relationships 保存修改
- [x] 17.4 `base.html`：navbar 新增"关系图"链接指向 /relationships
- [x] 17.5 `app.py`：新增 `GET /relationships` 路由，渲染 relationships.html 模板
- [x] 17.6 验证：关系图页面正常加载，编辑/保存/锁定功能正常

## 18. Release Notes 翻译支持

- [x] 18.1 `commentator.py`：更新 `translate_item()` 方法，当 item 有 release_notes 时，同时翻译 title+summary 和 release_notes，翻译结果存入 `translations[model_id]["release_notes_zh"]`
- [x] 18.2 `commentator.py`：更新 `translate_items()` 批量翻译方法，处理 release_notes 翻译（可能需要单独批次，因为 release_notes 较长）
- [x] 18.3 `index.html`：Release 卡片的翻译按钮点击后，翻译结果包含 release_notes_zh，展开面板中显示翻译后的完整日志
- [x] 18.4 验证：翻译 Release 条目时，完整日志也被翻译并正确展示

## 19. 集成测试与验收

- [x] 19.1 端到端测试：启动服务，手动触发抓取，验证 Releases 置顶、Trending 三维度 top 10、HN/Reddit 不出现
- [x] 19.2 测试生成概述：点击"生成概述"，验证摘要内容质量和展示位置
- [x] 19.3 测试深度解读：对 Release 条目点击"深入了解"，验证 6 维度输出完整
- [x] 19.4 测试多选分析：选中 3-5 条不同来源的条目，点击"专家分析"，验证模态框展示和分析质量
- [x] 19.5 测试每周周报：访问 /weekly，生成周报，验证内容覆盖度
- [x] 19.6 测试关系图：访问 /relationships，验证 LLM 自动生成的关系图合理，编辑/锁定功能正常
- [x] 19.7 测试向后兼容：加载旧的 JSON 报告（无新字段），验证不报错，新字段使用默认值
- [x] 19.8 测试模型切换：所有 AI 功能（摘要、分析、深度解读、周报）使用不同模型生成，验证结果独立存储
