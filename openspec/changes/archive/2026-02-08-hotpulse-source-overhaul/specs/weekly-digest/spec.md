# weekly-digest 规格说明

每周周报，汇总 release + trending，分析联动趋势

## ADDED Requirements

### Requirement: 周报 API 端点

系统 SHALL 提供周报功能，通过 GET `/api/weekly-digest?model_id=xxx` 访问。

#### Scenario: 请求生成周报

- WHEN 客户端发送 GET 请求到 `/api/weekly-digest?model_id=xxx`
- THEN 系统 SHALL 使用指定的 model_id 生成周报
- THEN 系统 SHALL 返回生成的周报内容

### Requirement: 周报数据聚合范围

周报 SHALL 聚合过去 7 天内所有报告的数据。

#### Scenario: 聚合一周内的报告

- WHEN 系统生成周报
- THEN 系统 SHALL 收集过去 7 天内的所有报告数据作为输入

### Requirement: 两阶段生成方法

周报生成 SHALL 采用两阶段方法：（a）收集本周所有报告的 fetch_summary 文本，（b）补充主要版本升级的原始 release notes 和 star 数超过 1000 的 trending 仓库信息。

#### Scenario: 两阶段数据收集

- WHEN 系统准备周报的 LLM 输入
- THEN 系统 SHALL 首先收集本周所有报告的 fetch_summary 文本
- THEN 系统 SHALL 补充主要版本升级（major version bump）的原始 release notes
- THEN 系统 SHALL 补充 star 数超过 1000 的 trending 仓库信息

### Requirement: LLM 周报分析内容

LLM 提示 SHALL 指示模型生成全面的周度分析，涵盖：（a）主要发布及其影响，（b）跨项目依赖链更新及其含义，（c）获得显著关注的 trending 项目，（d）可操作建议（立即升级 / 等待 / 观望），（e）生态系统趋势和模式。

#### Scenario: 周报内容完整性

- WHEN LLM 生成周报内容
- THEN 输出 SHALL 包含主要发布及其影响的分析
- THEN 输出 SHALL 包含跨项目依赖链更新及其含义
- THEN 输出 SHALL 包含获得显著关注的 trending 项目
- THEN 输出 SHALL 包含可操作建议（立即升级 / 等待 / 观望）
- THEN 输出 SHALL 包含生态系统趋势和模式

### Requirement: 周报存储格式

周报 SHALL 以 JSON 文件存储在 `reports/weekly/YYYY-WNN.json`（例如 2026-W06.json），包含字段：content、model_id、generated_at、source_reports（使用的报告路径列表）。

#### Scenario: 周报文件存储

- WHEN 周报生成完成
- THEN 系统 SHALL 将周报保存为 `reports/weekly/YYYY-WNN.json` 格式的文件
- THEN 文件 MUST 包含 content、model_id、generated_at、source_reports 字段
- THEN source_reports SHALL 列出所有用于生成该周报的报告文件路径

### Requirement: 前端周报页面

前端 SHALL 在 `/weekly` 路径提供专门的周报页面，展示最新的周报内容。

#### Scenario: 用户查看周报页面

- WHEN 用户访问 `/weekly` 页面
- THEN 页面 SHALL 展示最新的周报内容

### Requirement: 周报页面模型选择与生成

`/weekly` 页面 SHALL 允许用户选择模型并生成/重新生成周报。

#### Scenario: 用户选择模型生成周报

- WHEN 用户在 `/weekly` 页面选择一个模型并点击生成
- THEN 系统 SHALL 使用所选模型生成周报
- THEN 页面 SHALL 展示生成的周报内容

#### Scenario: 用户使用不同模型重新生成

- WHEN 用户选择不同的模型并重新生成周报
- THEN 系统 SHALL 使用新模型重新生成周报
- THEN 新生成的周报 SHALL 覆盖同一周的旧周报

### Requirement: 周报历史记录

`/weekly` 页面 SHALL 展示过往周报的历史记录。

#### Scenario: 查看历史周报

- WHEN 用户在 `/weekly` 页面查看历史记录
- THEN 页面 SHALL 列出所有已生成的周报
- THEN 用户 SHALL 能够点击查看任意历史周报的内容

### Requirement: 导航栏周报链接

导航栏 SHALL 包含指向周报页面的链接。

#### Scenario: 通过导航栏访问周报

- WHEN 用户点击导航栏中的周报链接
- THEN 系统 SHALL 导航到 `/weekly` 页面

### Requirement: 无报告时的处理

如果过去 7 天内没有报告，系统 SHALL 返回适当的提示信息，而非生成空周报。

#### Scenario: 过去 7 天无报告

- WHEN 系统尝试生成周报但过去 7 天内没有任何报告
- THEN 系统 SHALL 返回提示信息说明无可用数据
- THEN 系统 SHALL NOT 生成空的周报内容

### Requirement: 用户模型选择

用户 SHALL 能够在页面上通过模型选择器选择用于生成周报的模型。

#### Scenario: 模型选择器可用

- WHEN 用户访问 `/weekly` 页面
- THEN 页面 SHALL 展示模型选择器
- THEN 模型选择器 SHALL 列出所有可用的 LLM 模型

### Requirement: Token 预算控制

输入 SHALL 控制在约 5000 个中文字符以内，以 fetch_summary 作为主要输入，仅补充高优先级的原始内容。

#### Scenario: Token 预算限制

- WHEN 系统准备 LLM 输入
- THEN 输入文本 SHALL 控制在约 5000 个中文字符以内
- THEN 系统 SHALL 优先使用 fetch_summary 作为主要输入
- THEN 仅当预算允许时 SHALL 补充高优先级的原始 release notes 和 trending 数据
