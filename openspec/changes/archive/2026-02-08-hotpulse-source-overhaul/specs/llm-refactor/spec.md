# llm-refactor 规格说明

Commentator 拆分为 LLMClient + Analyzer + DigestGenerator

## ADDED Requirements

### Requirement: LLMClient 模块提取

系统 SHALL 将 Commentator 中共享的 LLM 调用逻辑提取到新的 `src/llm_client.py` 模块中。

#### Scenario: LLMClient 模块独立存在

- WHEN 重构完成后
- THEN `src/llm_client.py` SHALL 作为独立模块存在
- THEN 该模块 SHALL 包含所有 LLM 调用的共享逻辑

### Requirement: LLMClient 封装内容

LLMClient SHALL 封装：Anthropic/OpenAI 双 SDK 客户端创建、按 model_id 的客户端缓存、\_call_llm() 统一接口、Anthropic 的 Authorization header 剥离 event_hook。

#### Scenario: LLMClient 包含所有 LLM 基础设施

- WHEN 检查 LLMClient 类的实现
- THEN 该类 SHALL 包含 Anthropic 和 OpenAI 双 SDK 的客户端创建逻辑
- THEN 该类 SHALL 实现按 model_id 的客户端缓存机制
- THEN 该类 SHALL 包含统一的 LLM 调用接口
- THEN 该类 SHALL 包含 Anthropic 的 Authorization header 剥离 event_hook

### Requirement: LLMClient 统一调用接口

LLMClient SHALL 暴露单一异步方法：`call(model_id, system_prompt, user_message, max_tokens) -> str`。

#### Scenario: 统一调用接口

- WHEN 任何模块需要调用 LLM
- THEN SHALL 通过 `LLMClient.call(model_id, system_prompt, user_message, max_tokens)` 方法调用
- THEN 该方法 SHALL 返回 LLM 生成的字符串结果

### Requirement: LLMClient 内部路由

LLMClient SHALL 在内部处理模型配置查找、客户端初始化和 API 类型路由（anthropic vs openai）。

#### Scenario: 自动 API 类型路由

- WHEN 调用 `LLMClient.call()` 并传入一个 Anthropic 模型的 model_id
- THEN LLMClient SHALL 自动查找模型配置
- THEN LLMClient SHALL 初始化或复用 Anthropic 客户端
- THEN LLMClient SHALL 通过 Anthropic API 发送请求

#### Scenario: OpenAI 兼容模型路由

- WHEN 调用 `LLMClient.call()` 并传入一个 OpenAI 兼容模型的 model_id
- THEN LLMClient SHALL 自动路由到 OpenAI SDK 进行调用

### Requirement: Commentator 使用 LLMClient

现有的 Commentator 类 SHALL 重构为使用 LLMClient，而非自行管理客户端。

#### Scenario: Commentator 委托 LLM 调用

- WHEN Commentator 需要调用 LLM（评论或翻译）
- THEN Commentator SHALL 通过 LLMClient 实例进行调用
- THEN Commentator SHALL NOT 直接创建或管理 Anthropic/OpenAI 客户端

### Requirement: Commentator 保留职责

Commentator SHALL 仅保留：comment_items()、translate_items()、translate_item()、get_available_models() 以及批处理逻辑。

#### Scenario: Commentator 职责边界

- WHEN 检查重构后的 Commentator 类
- THEN 该类 SHALL 包含 comment_items()、translate_items()、translate_item()、get_available_models() 方法
- THEN 该类 SHALL 包含批处理逻辑
- THEN 该类 SHALL NOT 包含 LLM 客户端创建或管理逻辑

### Requirement: Analyzer 模块创建

系统 SHALL 创建新的 `src/analyzer.py` 模块，包含 Analyzer 类，处理：deep_dive(item, model_id)、analyze_items(items, model_id)、dependency_chain_analysis(items, relationships, model_id)。

#### Scenario: Analyzer 处理分析功能

- WHEN 需要执行深度分析或依赖链分析
- THEN SHALL 通过 Analyzer 类的相应方法处理
- THEN Analyzer SHALL 提供 deep_dive()、analyze_items()、dependency_chain_analysis() 方法

### Requirement: DigestGenerator 模块创建

系统 SHALL 创建新的 `src/digest.py` 模块，包含 DigestGenerator 类，处理：generate_fetch_summary(report, model_id)、generate_weekly_digest(reports, model_id)。

#### Scenario: DigestGenerator 处理摘要生成

- WHEN 需要生成 fetch 摘要或周报
- THEN SHALL 通过 DigestGenerator 类的相应方法处理
- THEN DigestGenerator SHALL 提供 generate_fetch_summary() 和 generate_weekly_digest() 方法

### Requirement: 依赖注入

Analyzer 和 DigestGenerator SHALL 通过构造函数接收 LLMClient 作为依赖（依赖注入）。

#### Scenario: LLMClient 跨模块共享

- WHEN 实例化 Analyzer 或 DigestGenerator
- THEN 构造函数 SHALL 接收 LLMClient 实例作为参数
- THEN 该 LLMClient 实例 SHALL 被用于所有 LLM 调用

### Requirement: Prompt 模板定义位置

所有 prompt 模板 SHALL 在各自模块中定义为常量（不在 config.yaml 中），评论 prompt 除外，其仍保持可配置。

#### Scenario: Prompt 模板位置

- WHEN 检查 Analyzer 模块的 prompt 模板
- THEN 分析相关的 prompt SHALL 定义为 `src/analyzer.py` 中的常量
- WHEN 检查 DigestGenerator 模块的 prompt 模板
- THEN 摘要相关的 prompt SHALL 定义为 `src/digest.py` 中的常量
- WHEN 检查评论 prompt
- THEN 评论 prompt SHALL 仍从配置文件中读取

### Requirement: app.py 统一实例化

app.py SHALL 实例化一个 LLMClient 并传递给 Commentator、Analyzer 和 DigestGenerator。

#### Scenario: 单一 LLMClient 实例

- WHEN app.py 启动时
- THEN SHALL 创建一个 LLMClient 实例
- THEN 该实例 SHALL 被传递给 Commentator、Analyzer、DigestGenerator 的构造函数
- THEN 所有模块 SHALL 共享同一个 LLMClient 实例

### Requirement: 无回归保证

重构 SHALL NOT 改变任何现有 API 行为——评论和翻译端点 SHALL 工作方式完全相同。

#### Scenario: Commentator 评论功能无回归

- WHEN 通过 API 调用评论功能
- THEN 输入输出行为 SHALL 与重构前完全一致

#### Scenario: Commentator 翻译功能无回归

- WHEN 通过 API 调用翻译功能
- THEN 输入输出行为 SHALL 与重构前完全一致

#### Scenario: 现有 API 端点兼容性

- WHEN 客户端调用任何现有 API 端点
- THEN 响应格式和行为 SHALL NOT 发生任何变化
