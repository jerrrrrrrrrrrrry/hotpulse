# trending-multi-dimension

GitHub Trending 同时支持 daily/weekly/monthly 三维度，不限语言，top 10 过滤。

## ADDED Requirements

### Requirement: since 配置支持多维度列表

`GitHubTrendingConfig.since` SHALL 接受字符串列表（如 `["daily", "weekly", "monthly"]`），默认值 SHALL 为包含全部三个维度的列表。

#### Scenario: 默认配置包含三个维度

- WHEN 用户未在配置中指定 `since` 字段
- THEN 系统 SHALL 默认使用 `["daily", "weekly", "monthly"]` 三个维度

#### Scenario: 自定义维度列表

- WHEN 用户将 `since` 配置为 `["daily", "monthly"]`
- THEN 系统 SHALL 仅采集 daily 和 monthly 两个维度的数据

### Requirement: languages 默认为空列表（全部语言）

`GitHubTrendingConfig.languages` SHALL 默认为空列表 `[]`，表示不限制编程语言。

#### Scenario: 空语言列表获取所有语言的趋势

- WHEN `languages` 配置为 `[]`
- THEN 系统 SHALL 获取所有编程语言的 trending 仓库，不做语言过滤

#### Scenario: 指定语言列表过滤

- WHEN `languages` 配置为 `["python", "rust"]`
- THEN 系统 SHALL 仅获取 Python 和 Rust 语言的 trending 仓库

### Requirement: 多维度并发采集

适配器 SHALL 对每个维度独立且并发地获取 trending 仓库数据。

#### Scenario: 三个维度并发获取

- WHEN 系统执行 trending 数据采集且配置了三个维度
- THEN 系统 SHALL 同时发起 daily、weekly、monthly 三个维度的请求
- THEN 每个维度的采集 SHALL 互不阻塞

#### Scenario: 单个维度失败不影响其他维度

- WHEN daily 维度的请求失败
- THEN weekly 和 monthly 维度 SHALL 仍然正常返回结果
- THEN 系统 SHALL 记录 daily 维度的错误日志

### Requirement: 每个维度仅返回 top 10

每个维度 SHALL 仅返回按增量 star 数降序排列的前 10 个仓库。

#### Scenario: top 10 过滤

- WHEN 某维度原始数据包含 25 个仓库
- THEN 系统 SHALL 按增量 star 数降序排序
- THEN 系统 SHALL 仅保留前 10 个仓库

#### Scenario: 不足 10 个时全部返回

- WHEN 某维度原始数据仅包含 7 个仓库
- THEN 系统 SHALL 返回全部 7 个仓库

### Requirement: HotItem 新增 dimension 字段

`HotItem` 模型 SHALL 新增 `dimension` 字段，用于标识该条目所属的时间维度。

#### Scenario: dimension 字段标识维度

- WHEN 系统从 daily 维度获取到一个 trending 仓库
- THEN 该 HotItem 的 `dimension` 字段 SHALL 为 `"daily"`

#### Scenario: 非 trending 数据源 dimension 为空

- WHEN HotItem 来自非 trending 数据源（如 Releases）
- THEN `dimension` 字段 SHALL 为 `None` 或空字符串

### Requirement: 前端按维度分组展示

前端 SHALL 将 trending 结果按维度分组展示，分别标记为 "Trending (Today)"、"Trending (This Week)"、"Trending (This Month)"。

#### Scenario: 三个维度分组显示

- WHEN 前端加载 trending 数据
- THEN SHALL 显示三个分组区域
- THEN 每个分组 SHALL 使用对应的标题："Trending (Today)"、"Trending (This Week)"、"Trending (This Month)"

#### Scenario: 仅配置部分维度时只显示对应分组

- WHEN 仅配置了 `["daily", "monthly"]` 两个维度
- THEN 前端 SHALL 仅显示 "Trending (Today)" 和 "Trending (This Month)" 两个分组

### Requirement: 侧边导航显示三个 trending 子条目

侧边导航 SHALL 为 trending 维度显示三个子条目，对应 daily/weekly/monthly。

#### Scenario: 导航栏展示 trending 子条目

- WHEN 用户查看侧边导航
- THEN SHALL 在 Trending 分类下显示三个子条目
- THEN 子条目 SHALL 分别对应 Today、This Week、This Month

### Requirement: since 字段向后兼容

`since` 配置字段 SHALL 保持向后兼容：如果提供的是单个字符串值，系统 MUST 将其视为包含一个元素的列表。

#### Scenario: 旧配置使用单个字符串

- WHEN `since` 配置为字符串 `"daily"`（而非列表）
- THEN 系统 SHALL 将其等价处理为 `["daily"]`
- THEN 系统 SHALL 正常运行，不报错

#### Scenario: 新配置使用列表格式

- WHEN `since` 配置为列表 `["daily", "weekly"]`
- THEN 系统 SHALL 直接使用该列表，无需转换
