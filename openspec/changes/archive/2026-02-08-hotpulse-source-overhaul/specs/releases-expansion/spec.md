# releases-expansion

GitHub Releases 扩展仓库列表、完整 release notes、翻译支持。

## ADDED Requirements

### Requirement: 扩展监控仓库列表至约 16 个

`config.yaml` 中的 repos 列表 SHALL 扩展至约 16 个仓库，覆盖以下类别：

- 核心工具：claude-code、opencode、codex、openclaw
- 生态系统：oh-my-opencode、superpowers、OpenSpec、everything-claude-code
- 竞品：aider、cline、continue、cursor、bolt.diy
- 依赖库：langchain、openai-python、bun

#### Scenario: 默认配置包含完整仓库列表

- WHEN 系统使用默认配置启动
- THEN repos 列表 SHALL 包含约 16 个仓库
- THEN 列表 SHALL 覆盖核心工具、生态系统、竞品和依赖库四个类别

#### Scenario: 用户可自定义仓库列表

- WHEN 用户在 config.yaml 中修改 repos 列表
- THEN 系统 SHALL 使用用户自定义的列表
- THEN 系统 SHALL 不强制包含默认仓库

### Requirement: HotItem 新增 release_notes 字段

`HotItem` 模型 SHALL 新增 `release_notes: str` 字段，用于存储完整的 release body 内容，MUST 保留原始 markdown 格式。

#### Scenario: release_notes 存储完整内容

- WHEN 适配器获取到一个 GitHub Release
- THEN `release_notes` 字段 SHALL 包含完整的 release body
- THEN markdown 格式（标题、列表、代码块等）SHALL 完整保留

#### Scenario: 无 release body 时字段为空

- WHEN GitHub Release 没有 body 内容
- THEN `release_notes` 字段 SHALL 为空字符串

### Requirement: summary 字段保持截断预览

`summary` 字段 SHALL 继续存储截断预览（300 字符，去除 markdown 格式），用于卡片展示。

#### Scenario: summary 截断为 300 字符

- WHEN release body 超过 300 字符
- THEN `summary` SHALL 截断为 300 字符
- THEN `summary` SHALL 去除 markdown 格式标记

#### Scenario: summary 与 release_notes 独立

- WHEN 一个 HotItem 同时拥有 summary 和 release_notes
- THEN `summary` SHALL 为纯文本截断版本
- THEN `release_notes` SHALL 为完整 markdown 版本

### Requirement: 适配器不截断 release_notes

适配器 SHALL NOT 对 `release_notes` 内容进行任何截断，MUST 保留完整内容。

#### Scenario: 长 release notes 完整保留

- WHEN GitHub Release body 包含 5000 字符的内容
- THEN `release_notes` SHALL 完整存储全部 5000 字符
- THEN 内容 SHALL 不被截断或摘要化

### Requirement: 前端卡片支持展开完整日志

前端卡片 SHALL 默认显示 summary，并提供"展开完整日志"按钮来展示 `release_notes` 的完整内容。

#### Scenario: 默认显示摘要

- WHEN 用户查看 Releases 卡片
- THEN 卡片 SHALL 默认显示 summary 内容
- THEN 卡片 SHALL 显示"展开完整日志"按钮

#### Scenario: 点击展开显示完整内容

- WHEN 用户点击"展开完整日志"按钮
- THEN 卡片 SHALL 展示 `release_notes` 的完整 markdown 渲染内容
- THEN 按钮文字 SHALL 变为"收起"

#### Scenario: 无 release_notes 时不显示展开按钮

- WHEN HotItem 的 `release_notes` 为空
- THEN 卡片 SHALL NOT 显示"展开完整日志"按钮

### Requirement: release_notes 支持翻译

翻译后的 release_notes 内容 SHALL 存储在 `translations[model_id]["release_notes_zh"]` 字段中。

#### Scenario: 翻译包含 release_notes

- WHEN 用户对一个包含 release_notes 的 HotItem 触发翻译
- THEN 系统 SHALL 翻译 title、summary 和 release_notes
- THEN 翻译后的 release_notes SHALL 存储在 `translations[model_id]["release_notes_zh"]`

#### Scenario: 无 release_notes 时仅翻译标题和摘要

- WHEN 用户对一个 release_notes 为空的 HotItem 触发翻译
- THEN 系统 SHALL 仅翻译 title 和 summary
- THEN `translations` 中 SHALL NOT 包含 `release_notes_zh` 键

### Requirement: 翻译按钮同时翻译所有内容

翻译按钮 SHALL 在 release_notes 存在时同时翻译 title、summary 和 release_notes。

#### Scenario: 一键翻译全部内容

- WHEN 用户点击翻译按钮且 HotItem 包含 release_notes
- THEN 系统 SHALL 在一次翻译请求中处理 title、summary 和 release_notes
- THEN 翻译结果 SHALL 同时更新到对应的翻译字段

### Requirement: from_dict 和 to_dict 序列化支持

`HotItem.from_dict()` 和 `to_dict()` SHALL 正确序列化和反序列化新增的 `release_notes` 字段。

#### Scenario: to_dict 包含 release_notes

- WHEN 调用 HotItem 的 `to_dict()` 方法
- THEN 返回的字典 SHALL 包含 `release_notes` 键及其值

#### Scenario: from_dict 解析 release_notes

- WHEN 从包含 `release_notes` 的字典创建 HotItem
- THEN `release_notes` 字段 SHALL 被正确赋值

#### Scenario: 向后兼容旧报告数据

- WHEN 从不包含 `release_notes` 键的旧字典创建 HotItem
- THEN `release_notes` 字段 SHALL 默认为空字符串
- THEN 系统 SHALL 不报错
