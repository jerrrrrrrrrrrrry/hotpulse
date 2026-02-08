# dependency-chain 规格说明

LLM 自动生成/维护仓库关系图 + 用户可编辑锁定 + 联动影响分析 + 升级建议

## ADDED Requirements

### Requirement: 仓库关系图存储

系统 SHALL 在 `config/repo_relationships.yaml` 中维护一份仓库关系图。

#### Scenario: 关系图文件持久化

- WHEN 系统启动时
- THEN 系统 SHALL 从 `config/repo_relationships.yaml` 加载关系图到内存缓存
- THEN 关系图在文件被修改时 SHALL 重新加载

### Requirement: LLM 首次自动生成关系图

当关系图文件不存在时，系统 SHALL 使用 LLM 自动生成关系图，以监控仓库列表及其 GitHub 描述作为输入。

#### Scenario: 首次运行自动生成

- WHEN 系统首次运行且 `config/repo_relationships.yaml` 不存在
- THEN 系统 SHALL 将所有监控仓库的名称和 GitHub 描述发送给 LLM
- THEN LLM SHALL 生成仓库间的关系图并写入 `config/repo_relationships.yaml`

### Requirement: 关系字段定义

每条关系 SHALL 包含以下字段：from、to、type（depends_on | ecosystem | competitive | community）、strength（0-1）、reason（LLM 生成的解释）、user_locked（布尔值）。

#### Scenario: 关系数据结构完整性

- WHEN 创建或更新一条关系时
- THEN 该关系 MUST 包含 from、to、type、strength、reason、user_locked 全部字段
- THEN type 字段 MUST 为 depends_on、ecosystem、competitive、community 之一
- THEN strength 字段 MUST 为 0 到 1 之间的浮点数

### Requirement: 仓库条目字段定义

每个仓库条目 SHALL 包含：full_name（owner/repo）、category、description。

#### Scenario: 仓库条目数据结构

- WHEN 关系图中添加一个仓库条目时
- THEN 该条目 MUST 包含 full_name（格式为 owner/repo）、category、description 字段

### Requirement: 关系图元数据

关系图 SHALL 包含元数据：version、last_updated、last_updated_by（llm | user）。

#### Scenario: 元数据自动更新

- WHEN 关系图被 LLM 或用户修改时
- THEN 元数据中的 last_updated SHALL 更新为当前时间
- THEN last_updated_by SHALL 设置为 "llm" 或 "user"（取决于修改来源）

### Requirement: Fetch 后 LLM 自动评估关系更新

每次 fetch 后，系统 SHALL 将新的 release notes 发送给 LLM，评估是否需要更新关系（添加/修改/删除）。

#### Scenario: LLM 在 fetch 后更新关系图

- WHEN 一次 fetch 完成并获取到新的 release notes
- THEN 系统 SHALL 将新 release notes 发送给 LLM 进行关系评估
- THEN LLM SHALL 返回需要添加、修改或删除的关系变更
- THEN 系统 SHALL 应用这些变更到关系图

### Requirement: 用户锁定关系保护

`user_locked: true` 的关系 SHALL NOT 被 LLM 自动更新修改。

#### Scenario: 用户锁定关系阻止 LLM 修改

- WHEN LLM 自动更新尝试修改一条 `user_locked: true` 的关系
- THEN 该关系 SHALL NOT 被修改
- THEN 其他未锁定的关系 SHALL 正常更新

### Requirement: 前端关系图查看页面

前端 SHALL 在 `/relationships` 路径提供关系图查看页面。

#### Scenario: 用户访问关系图页面

- WHEN 用户访问 `/relationships` 页面
- THEN 页面 SHALL 展示所有仓库及其关系

### Requirement: 前端关系图编辑功能

`/relationships` 页面 SHALL 允许用户：查看所有仓库和关系、编辑关系属性、锁定/解锁关系、手动添加/删除关系。

#### Scenario: 用户通过前端编辑关系

- WHEN 用户在 `/relationships` 页面编辑一条关系的属性
- THEN 修改 SHALL 通过 API 保存到关系图文件
- THEN 该关系的 user_locked SHALL 可被用户切换

#### Scenario: 用户手动添加关系

- WHEN 用户在 `/relationships` 页面手动添加一条新关系
- THEN 新关系 SHALL 包含所有必需字段并保存到关系图

### Requirement: 依赖链分析包含邻居仓库

在执行依赖链分析（fetch-summary、multi-select-analysis 或 deep-dive 期间）时，系统 SHALL 查询关系图中受影响仓库的 1-2 跳邻居，并将其包含在 LLM 提示中。

#### Scenario: 依赖分析包含邻居仓库

- WHEN 对某个仓库执行依赖链分析
- THEN 系统 SHALL 从关系图中查询该仓库的 1-2 跳邻居
- THEN 邻居仓库信息 SHALL 被包含在发送给 LLM 的提示中

### Requirement: LLM 分析输出内容

LLM 分析输出 SHALL 包含：哪些相关项目受到影响、影响严重程度、是否建议立即升级。

#### Scenario: 分析输出包含影响评估

- WHEN LLM 完成依赖链分析
- THEN 输出 SHALL 包含受影响的相关项目列表
- THEN 输出 SHALL 包含每个项目的影响严重程度
- THEN 输出 SHALL 包含是否建议立即升级的建议

### Requirement: 关系图 API — 读取

新 API 端点 GET `/api/relationships` SHALL 返回当前关系图的 JSON 格式数据。

#### Scenario: 获取关系图数据

- WHEN 客户端发送 GET 请求到 `/api/relationships`
- THEN 系统 SHALL 返回完整的关系图 JSON 数据

### Requirement: 关系图 API — 更新

新 API 端点 PUT `/api/relationships` SHALL 接受来自前端编辑器的关系图更新。

#### Scenario: 前端提交关系图更新

- WHEN 客户端发送 PUT 请求到 `/api/relationships` 并附带更新后的关系图数据
- THEN 系统 SHALL 验证并保存更新到 `config/repo_relationships.yaml`
- THEN 内存缓存 SHALL 同步更新

### Requirement: 关系图启动加载与缓存

关系图 SHALL 在系统启动时加载一次并缓存在内存中，当文件被修改时重新加载。

#### Scenario: 关系图跨重启持久化

- WHEN 系统重启
- THEN 系统 SHALL 从 `config/repo_relationships.yaml` 重新加载关系图
- THEN 之前保存的所有关系和锁定状态 SHALL 完整保留
