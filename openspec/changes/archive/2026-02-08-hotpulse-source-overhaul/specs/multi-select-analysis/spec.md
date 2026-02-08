# multi-select-analysis

多选条目 + LLM 专家级跨项目分析。

## ADDED Requirements

### Requirement: 条目多选复选框

每个内容卡片 SHALL 包含一个复选框，允许用户选择该条目进行批量分析。

#### Scenario: 选择多个条目进行分析

- WHEN 用户勾选多个内容卡片的复选框
- THEN 浮动操作栏 SHALL 显示已选条目数量
- THEN 用户点击"专家分析"按钮后，系统 SHALL 调用 `POST /api/analyze`，请求体为 `{items: [{source, index}, ...], json_path, model_id}`

### Requirement: 浮动操作栏与专家分析按钮

前端 SHALL 显示浮动操作栏（或工具栏），展示已选条目数量和"专家分析"按钮（附带模型选择器）。当没有选中任何条目时，"专家分析"按钮 SHALL 处于禁用状态。

#### Scenario: 空选择时按钮禁用

- WHEN 没有任何条目被选中
- THEN "专家分析"按钮 SHALL 处于禁用状态，不可点击
- THEN 浮动操作栏 SHALL 显示已选数量为 0

### Requirement: 后端条目解析与上下文构建

后端 SHALL 从报告中解析所有选中条目，并格式化完整上下文（标题、摘要、release_notes（如有）、来源、已有 AI 评论）发送给 LLM。

#### Scenario: 分析请求包含完整上下文

- WHEN 后端收到分析请求
- THEN 后端 SHALL 解析所有选中条目并附带完整上下文信息
- THEN LLM 提示词 SHALL 包含每个条目的标题、摘要、发布说明、来源及已有 AI 评论

### Requirement: LLM 专家分析提示词规范

LLM 提示词 SHALL 指示模型以高级技术分析师身份提供：(a) 每个更新的影响分析；(b) 跨项目依赖链效应；(c) 需要密切关注的建议；(d) 是否应立即升级或等待；(e) 可能受影响的相关项目。

#### Scenario: 分析结果在模态框中展示

- WHEN LLM 返回分析结果
- THEN 分析结果 SHALL 以格式化 Markdown 渲染的形式显示在模态对话框中
- THEN 模态框 SHALL 包含影响分析、依赖链效应、建议等结构化内容

### Requirement: 分析结果持久化

分析结果 SHALL 持久化存储在 Report JSON 中，新增顶层字段 `analyses: list[dict]`，每个 dict 包含 `{items: [...], model_id, content, timestamp}`。

#### Scenario: 历史分析可再次访问

- WHEN 用户关闭分析模态框后
- THEN 用户 SHALL 能够重新打开并查看之前的分析结果
- THEN 所有历史分析 SHALL 持久化存储在报告 JSON 的 `analyses` 字段中

### Requirement: 全选与取消全选

系统 SHALL 提供"全选/取消全选"切换按钮，方便用户快速选择或取消所有条目。

#### Scenario: 全选切换

- WHEN 用户点击"全选"按钮
- THEN 当前页面所有条目 SHALL 被选中，复选框全部勾选
- WHEN 用户再次点击（变为"取消全选"）
- THEN 所有条目 SHALL 被取消选中
