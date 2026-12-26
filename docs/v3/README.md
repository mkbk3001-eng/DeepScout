# DeepScout 3.1 · 多来源调研工作台

[操作实录 · 25 秒](live.mp4) · [静音导览](demo.mp4) · [逐次测量数据](measurements.json)

![系统流程](architecture.svg)

## 本机实测

采用 3 条固定论文笔记。预热一次后串行执行 10 轮，从创建任务到检索、审核、撰写，再重新读取已完成的检查点。10 轮都返回三条来源和非空报告，重新读取的版本均一致。

| 阶段 | 耗时中位数 |
|---|---:|
| 规划 | 37.53 ms |
| 采集 | 1587.84 ms |
| 审核 | 30.03 ms |
| 写作 | 28.40 ms |
| 全程含恢复核验 | 1694.82 ms |

全程 P95 为 1721.39 ms。耗时主要集中在采集阶段，包含启动本地 MCP 子进程。未测联网搜索或模型生成，也未模拟崩溃。

运行 `python measure_local.py` 复测。每次使用独立的临时目录内 SQLite 文件，保留该文件，不写入现有任务库。

Windows / Python 3.12.10，单用户，直接调用 Python 核心逻辑。P95 使用最近秩法。样本较小，结果仅供本机对比，不代表生产环境性能。


[English](README.en.md) · [接口示例](API.md) · [OpenAPI](openapi.json)

## 3.1 快速体验

使用 Python 3.12 在独立虚拟环境里安装依赖，也可以直接用 Docker。默认示例无需密钥。仅供本机单用户使用，不要开放到公网。

```sh
docker compose up -d --build
```

容器首页为 http://127.0.0.1:18312/ ，数据保存在独立的 storage 卷。可用 `docker compose stop` 暂停。
本机启动后访问 http://127.0.0.1:8312/docs 查看 FastAPI 文档，或访问 /health 检查进程。
模型密钥只放在本地 .env 中。GitHub Actions 会在推送和拉取请求时运行单元测试、检查 Compose 并构建镜像。
调研任务通过 SQLite 保存，应用重启后可根据版本继续。

Windows x64 / Python 3.12。本机已安装的版本直接运行最后一行。从源码包启动时在 DeepScout 目录执行

```powershell
python -m pip install --target .v3lib -r requirements.txt
python -B -m unittest -v
python -B app.py
```

访问 http://127.0.0.1:8312/ 。旧版保留在 /v1 和 /v2。V2 的浏览器历史和 V3 的 SQLite 任务各自独立。

## 体验

- 离线示例使用三份预置论文笔记，通过本机 MCP 调用。示例报告是预置内容。
- 切换网页、论文或综合模式，输入主题，最多四个方向。仅规划后可编辑方向再继续。网页默认通过 DDGS 请求 Yahoo，未取得结果时回退到 Wikipedia 并标注。可在 .env 中配置 BRAVE_SEARCH_API_KEY 改用 Brave Search API，可能计费。论文使用 Crossref。网页结果仅为摘要，不抓取网页全文。外部服务可能限流或暂不可用。
- 复制 .env.example 为 .env 并填入 DEEPSEEK_API_KEY 后重启，按需勾选。会提交主题和外部检索资料，可能产生费用。未配置时只用规则和原始资料。模型的规划、审核、改写、写作调用记录成功解析的令牌数，仅供参考。不要输入机密内容。
- 每阶段自动保存，点击暂停会等待当前阶段完成。刷新或重启后从「本机任务」选取历史记录，手动继续。关闭页面时若当前阶段未提交，恢复会重做该阶段，外部调用可能重复计费。
- 下载 Markdown 保留来源和证据局限。模型生成引用只检查编号，仍然需要人工核实。

## 流程

```mermaid
flowchart LR
 A[计划] --> B[MCP 并发检索]
 B --> C[去重及相关性审核]
 C -->|缺口且未补搜| D[改写查询]
 D --> E[MCP 补搜]
 E --> C
 C -->|材料充分或达到上限| F[写作或提示证据不足]
```

engine.py 使用 LangGraph 和 SqliteSaver。/step 每次执行一个节点并通过 SSE 推送记录；/jobs 支持查看本机任务和恢复状态。检查点版本防止重复推进。任务和检索资料保存在 research.sqlite3，不打入源码包。单进程串行推进任务，每次最多三个并发工具调用。bridge.py 是 MCP 客户端，tools_server.py 是本地 stdio 服务端，注册 search_web、search_papers、sample_notes 三个固定工具。

未使用模型时按词项覆盖率筛选候选。每个方向少于两条被选中的独立 URL 或 DOI 时追加一次改写查询，整体最多补搜一轮。独立 URL 未必代表独立信源。可用摘要数也不代表结论可信度。每个阶段的耗时包含工具子进程启动时间。

## 历史版本说明

# DeepScout

## V2 · LangGraph 调研工作台

本机版本已经配好依赖。源码包使用 Python 3.12，在项目目录内执行

```powershell
python -m pip install --target .runtime -r requirements.txt
python -B -m unittest -v
python app.py
```

打开 http://127.0.0.1:8312 。仅供本机单用户运行。保留旧版页面 /v1 和原 POST / 接口。

### 演示流程

1. 首页默认打开离线示例，采用三条预置笔记，无模型请求。
2. 选择联网检索，输入 RAG，点击生成计划，检查或修改英文检索短语。未配置模型时以规则追加方法、评测和局限三个方向。自定义主题优先使用英文关键词。
3. 点击开始调研。留空时自动规划，已有方向时按用户确认的计划运行。每个方向最多发出 3 次请求，优先使用有摘要的论文，最后一次放宽过滤条件。每个方向最多取 4 条。显示连接失败与空结果。
4. 查看资料和 DOI，下载 Markdown。主动运行的报告保存在当前浏览器 localStorage，历史中可恢复查看。共享电脑请勿输入敏感信息。

### 架构

```mermaid
flowchart LR
 A[Planner] --> B[ThreadPoolExecutor + Crossref]
 B --> C[DOI 去重与摘要筛选]
 C --> D[Reviewer]
 D --> E[Writer]
 E --> F[引用编号校验]
```

workflow.py 使用 LangGraph StateGraph 编排，POST /research 通过 SSE 推送阶段和完成事件。agents.py 隔离规划、审核和写作的模型请求。手动指定方向会跳过模型规划。模型审核和写作仅使用带材料的来源。引用检查只确认编号在所选范围内，不能证明结论成立。摘要截取前 1200 个字符，未核对全文。未启用模型时提供摘录或离线样例，不生成概括性结论。

启用 DeepSeek 会向模型发送主题与材料，可能产生费用。Token 数按成功返回并解析的调用累加，单独生成计划的消耗独立显示，不作为账单。历史保存在浏览器，未实现运行中断点续跑。

## V1 存档说明（仅对应 /v1）



论文检索和资料整理工作台。

## 快速体验

Python 3.10+，仅使用标准库。在本目录执行 `python app.py`，打开 http://127.0.0.1:8312 。运行 `python -B -m unittest` 验证核心逻辑。

默认用三篇论文的预置笔记演示。自定义主题时请同步填写英文检索词并勾选联网。Crossref 只接收检索词。可直接导出 Markdown。

## 可选模型

复制 .env.example 为 .env，在本机填入 DEEPSEEK_API_KEY。勾选模型选项会向 DeepSeek 发送问题和检索材料，并可能产生费用。不要上传敏感内容。请核实生成文本与引用是否一致。

## 数据流

```mermaid
flowchart LR
A[手动检索计划] --> B[并发检索 Crossref] --> C[DOI 去重] --> E[题名与可用摘要]
E --> F[本地摘录]
E --> G[DeepSeek]
```

## 原型边界

仅供单用户本机运行。每个方向最多取四条，搜索失败的方向计零条。无全文验证、自动规划或多 Agent 执行。

[作者](https://github.com/mkbk3001-eng)


