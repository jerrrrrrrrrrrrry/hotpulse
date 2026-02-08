# source-config

数据源开关控制、HN/Reddit 默认关闭、Releases 置顶展示顺序。

## ADDED Requirements

### Requirement: 数据源启用开关

每个数据源在 `config.yaml` 中 SHALL 拥有一个 `enabled` 布尔字段，用于控制该数据源是否参与数据采集和前端展示。

#### Scenario: 通过配置切换数据源开关

- WHEN 用户将某数据源的 `enabled` 字段设置为 `false`
- THEN 系统 SHALL 跳过该数据源的数据采集
- THEN 前端 SHALL 不展示该数据源的任何内容

#### Scenario: 启用已关闭的数据源

- WHEN 用户将某数据源的 `enabled` 字段从 `false` 改为 `true`
- THEN 系统 SHALL 在下次采集周期中包含该数据源
- THEN 前端 SHALL 展示该数据源的内容

### Requirement: HackerNews 和 Reddit 默认关闭

HackerNews 和 Reddit 数据源在 `config.yaml` 中 SHALL 默认设置为 `enabled: false`。

#### Scenario: 默认配置下 HN 和 Reddit 不采集

- WHEN 系统使用默认配置启动
- THEN HackerNews 数据源 SHALL 处于关闭状态
- THEN Reddit 数据源 SHALL 处于关闭状态
- THEN 其他数据源（如 GitHub Trending、GitHub Releases）SHALL 保持启用状态

### Requirement: 数据源展示顺序可配置且 Releases 置顶

前端数据源的展示顺序 SHALL 可通过配置控制，GitHub Releases MUST 始终置顶显示在第一位。

#### Scenario: Releases 始终显示在最前

- WHEN 前端加载数据源列表
- THEN GitHub Releases SHALL 始终显示在第一个位置
- THEN 其余数据源 SHALL 按配置的顺序依次排列

#### Scenario: 自定义展示顺序

- WHEN 用户在配置中调整数据源的展示顺序
- THEN 前端 SHALL 按照新的顺序展示数据源（Releases 仍然置顶）

### Requirement: 侧边导航反映数据源展示顺序

侧边导航栏 SHALL 按照数据源展示顺序排列，Releases MUST 位于顶部。

#### Scenario: 侧边导航顺序与展示顺序一致

- WHEN 用户查看侧边导航栏
- THEN 导航项 SHALL 按照配置的数据源展示顺序排列
- THEN Releases 导航项 SHALL 位于最顶部

### Requirement: 数据源过滤器仅显示已启用的数据源

数据源过滤复选框 SHALL 仅展示 `enabled: true` 的数据源，已关闭的数据源 MUST NOT 出现在过滤选项中。

#### Scenario: 关闭的数据源不出现在过滤器中

- WHEN HackerNews 的 `enabled` 设置为 `false`
- THEN 前端数据源过滤复选框中 SHALL NOT 显示 HackerNews 选项

#### Scenario: 所有启用的数据源均出现在过滤器中

- WHEN 系统有 3 个数据源启用、2 个数据源关闭
- THEN 过滤复选框 SHALL 仅显示 3 个启用的数据源选项
