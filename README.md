# HotPulse

HotPulse 是一个面向 AI 编程工具生态的热点聚合与分析系统。它会抓取多来源资讯（GitHub Trending、GitHub Releases、Web Search 等），并结合 LLM 生成评论、翻译、概述、深度解读、跨项目联动分析与周报。

## 功能亮点

- 多源抓取：GitHub Releases、GitHub Trending（daily/weekly/monthly）、Web Search（可配置）
- AI 评论与翻译：支持多模型，评论/翻译结果按模型独立保存，不互相覆盖
- Release 完整日志：保留 release notes 原文并支持翻译展示
- 抓取概述：一键生成本次抓取摘要（支持模型切换）
- 深度解读：单条内容 6 维度分析（是什么、亮点、影响、关联、建议、资源）
- 多选专家分析：选中多条资讯后生成综合分析
- 周报生成：自动汇总近 7 天报告并输出周度分析
- 关系图管理：自动维护仓库关系图，支持前端可视化编辑与锁定关系

## 技术栈

- 后端：FastAPI + APScheduler
- 抓取：httpx + 自定义 adapters
- 前端：Jinja2 + Vue 3 CDN + 原生 JS
- LLM：OpenAI 兼容接口 + Anthropic 兼容接口（通过统一 LLMClient）
- 数据：本地 JSON/Markdown 文件

## 快速开始

### 1) 安装依赖

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2) 准备配置

```bash
cp config.example.yaml config.yaml
```

然后编辑 `config.yaml`：

- 填写 `ai.models.*.api_key`
- 按需调整数据源开关和仓库列表
- 按需调整默认模型与调度间隔

### 3) 启动服务

```bash
python run.py
```

默认地址：`http://localhost:8080`

## 页面说明

- `/`：首页，查看最新报告、翻译/评论、生成概述、深度解读、多选分析
- `/history`：历史报告列表
- `/weekly`：周报页面（生成与查看历史周报）
- `/relationships`：仓库关系图管理页面

## 主要 API

- `POST /fetch`：手动触发一次抓取
- `GET /api/models`：获取可用模型列表
- `POST /api/translate`：翻译单条内容
- `POST /api/comment`：评论单条内容
- `POST /api/fetch-summary`：生成本次抓取概述
- `POST /api/deep-dive`：生成单条深度解读
- `POST /api/analyze`：对多条选中项做专家分析
- `GET /api/weekly-digest`：生成周报
- `GET /api/relationships`：读取关系图
- `PUT /api/relationships`：保存关系图编辑

## 目录结构

```text
hotpulse/
├─ run.py
├─ requirements.txt
├─ config.example.yaml
├─ config/                     # 关系图等运行期配置
├─ docs/
├─ reports/                    # 报告输出（json + markdown + weekly）
├─ src/
│  ├─ app.py                   # FastAPI 入口与路由
│  ├─ engine.py                # 抓取编排引擎
│  ├─ llm_client.py            # 统一 LLM 客户端
│  ├─ commentator.py           # 评论/翻译
│  ├─ analyzer.py              # 深度解读/多选分析/联动分析
│  ├─ digest.py                # 抓取概述/周报
│  ├─ relationship_manager.py  # 关系图加载/更新/保存
│  ├─ adapters/                # 各数据源抓取适配器
│  └─ templates/               # 前端页面模板
└─ static/
```

## 配置提示

- `sources.github_trending.since` 支持同时配置 `daily/weekly/monthly`
- `sources.github_releases.repos` 可维护你关注的仓库集合
- `display_order` 控制前端分区展示顺序
- `schedule.interval_minutes = 0` 表示关闭定时抓取，仅手动触发

## 常见问题

- `ImportError: Using SOCKS proxy, but the 'socksio' package is not installed`  
  安装 `httpx[socks]` 或清理代理环境变量后重试。

- 页面提示“服务未就绪”  
  通常是应用尚未完成启动，或 `config.yaml` 模型配置不完整。

- LLM 请求失败（401/403/超时）  
  检查 `config.yaml` 中模型 `base_url`、`api_key`、`model` 是否正确。

## 安全建议

- `config.yaml` 包含本地敏感配置，已被 `.gitignore` 忽略
- 提交代码时使用 `config.example.yaml`，不要提交真实 API Key
