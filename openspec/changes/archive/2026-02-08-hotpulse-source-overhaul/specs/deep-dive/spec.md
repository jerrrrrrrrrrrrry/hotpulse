# deep-dive

单条内容 6 维度深度解读（是什么、亮点、影响、关联、建议、资源）。

## ADDED Requirements

### Requirement: 深入了解按钮

每个内容卡片 SHALL 包含一个"深入了解"按钮，允许用户对单条内容发起深度分析。

#### Scenario: 首次对条目进行深度分析

- WHEN 用户点击某条内容卡片的"深入了解"按钮
- THEN 系统 SHALL 调用 `POST /api/deep-dive`，请求体为 `{source, index, json_path, model_id}`
- THEN 后端 SHALL 解析目标条目并附带完整上下文（标题、URL、摘要、release_notes、来源、已有评论/翻译）

### Requirement: 六维度分析提示词规范

LLM 提示词 SHALL 指示模型严格按照以下 6 个维度提供分析：

- 🔍 这是什么：一段话解释该项目/更新是什么以及解决什么问题
- ⭐ 核心亮点：本次更新/项目最值得关注的 2-3 个要点
- 🎯 对你的影响：作为 AI 开发者 / Claude Code 用户，这对你意味着什么
- 🔗 生态关联：与其他被监控项目（opencode、superpowers 等）的关系
- 📋 建议：明确建议——立即升级 / 持续关注 / 忽略，并附理由
- 📚 相关资源：推荐阅读的链接、文档、讨论帖

#### Scenario: 生态关联引用已知关系

- WHEN LLM 生成深度分析
- THEN 后端 SHALL 在提示词中包含 `repo_relationships.yaml` 上下文
- THEN 分析的"生态关联"维度 SHALL 引用已知的生态系统关系

### Requirement: 内联展开面板展示

深度分析结果 SHALL 以可展开面板的形式在卡片内部内联显示（非模态框）。

#### Scenario: 展开与折叠面板

- WHEN 深度分析结果返回
- THEN 结果 SHALL 以可展开面板形式显示在对应卡片内部
- WHEN 用户点击折叠按钮
- THEN 面板 SHALL 收起，但分析数据保留

### Requirement: 按模型缓存结果

分析结果 SHALL 存储在 HotItem 的新字段 `deep_dives: dict` 中，以 model_id 为键，分析文本为值。若该条目+模型的深度分析已存在，SHALL 立即显示缓存结果而无需重新调用 LLM。

#### Scenario: 显示缓存结果

- WHEN 用户对已有深度分析的条目点击"深入了解"且选择的模型已有缓存
- THEN 系统 SHALL 立即显示缓存的分析结果，不调用 LLM

#### Scenario: 不同模型生成不同分析

- WHEN 用户选择一个不同的模型对同一条目进行深度分析
- THEN 系统 SHALL 使用新模型调用 LLM 生成分析
- THEN 新结果 SHALL 以新 model_id 为键单独存储，不覆盖之前模型的结果

### Requirement: 数据序列化

`HotItem.from_dict()` 和 `to_dict()` SHALL 正确序列化/反序列化新增的 `deep_dives` 字段。

#### Scenario: 序列化与反序列化

- WHEN HotItem 包含 deep_dives 数据并调用 `to_dict()`
- THEN 输出的字典 SHALL 包含 `deep_dives` 字段及其所有模型的分析结果
- WHEN 从包含 `deep_dives` 的字典调用 `from_dict()`
- THEN 还原的 HotItem SHALL 正确包含所有深度分析数据
