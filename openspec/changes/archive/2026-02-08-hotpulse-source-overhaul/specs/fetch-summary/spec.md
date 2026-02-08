# fetch-summary

单次抓取后一键生成中文概述，重大更新置顶提醒。

## ADDED Requirements

### Requirement: 概述生成按钮

前端 SHALL 在操作栏区域显示"生成概述"按钮，并附带模型选择下拉框，允许用户选择用于生成概述的 LLM 模型。

#### Scenario: 首次生成概述

- WHEN 用户在操作栏点击"生成概述"按钮并选择了一个模型
- THEN 系统 SHALL 调用 `POST /api/fetch-summary`，请求体为 `{json_path, model_id}`
- THEN 后端 SHALL 收集当前报告中的所有条目，格式化为结构化输入并发送给 LLM
- THEN LLM 生成的概述 SHALL 以醒目卡片形式显示在页面顶部（操作栏下方、来源分区上方）

### Requirement: LLM 概述提示词规范

LLM 提示词 SHALL 指示模型完成以下任务：(a) 生成标题式中文摘要，概括关键事件；(b) 将重大发布/更新置顶并添加注意标记；(c) 标注被监控仓库之间的依赖链影响。

#### Scenario: 概述高亮重大发布

- WHEN LLM 生成概述且当前报告包含重大版本发布
- THEN 概述 SHALL 将重大发布/更新置于顶部，并使用注意标记进行高亮
- THEN 概述 SHALL 标注被监控项目之间的依赖链影响

### Requirement: 概述持久化存储

概述 SHALL 存储在 Report JSON 中作为顶层字段：`fetch_summary`（文本）、`fetch_summary_model`（模型 ID）、`fetch_summary_ts`（ISO 时间戳）。`Report.from_dict()` 和 `to_dict()` SHALL 正确序列化/反序列化这些新字段。

#### Scenario: 页面加载时显示已有概述

- WHEN 用户加载一个已存在概述的报告页面
- THEN 前端 SHALL 立即显示已有概述（无需点击按钮）
- THEN 概述卡片 SHALL 包含生成时使用的模型信息和时间戳

### Requirement: 概述重新生成

用户 SHALL 能够使用不同模型重新生成概述，新结果将覆盖之前的概述。

#### Scenario: 使用不同模型重新生成概述

- WHEN 用户选择一个不同的模型并再次点击"生成概述"
- THEN 系统 SHALL 使用新模型重新调用 LLM 生成概述
- THEN 新概述 SHALL 覆盖之前存储的 `fetch_summary`、`fetch_summary_model` 和 `fetch_summary_ts` 字段

### Requirement: 概述卡片视觉样式

概述卡片 SHALL 具有区别于普通内容卡片的视觉样式（例如高亮边框、图标），使其在页面中醒目突出。

#### Scenario: 概述卡片视觉区分

- WHEN 概述卡片渲染在页面上
- THEN 卡片 SHALL 使用与普通内容卡片不同的视觉样式（如高亮边框、专属图标）
- THEN 卡片 SHALL 位于操作栏下方、来源分区上方的醒目位置
