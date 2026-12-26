# DeepScout 4.0 · 可恢复的多来源调研

[English](README.en.md) · [操作实录](docs/demo-v4.mp4) · [接口示例](docs/API.md) · [OpenAPI](docs/openapi.json) · [个人主页](https://mkbk3001-eng.github.io/)

把调研拆成可暂停的阶段，先审阅检索计划，再采集证据、审核来源并导出报告。

![新版工作台](docs/workbench.jpg)

## 快速体验

```sh
docker compose up -d --build
```

打开 http://127.0.0.1:18312/ 。打开离线示例，点击「仅规划」，继续检索后点击暂停。刷新网页，从历史任务恢复到审核阶段，完成后核对引用并导出 Markdown。

容器使用独立的 storage 卷。可设置 HOST_PORT 避免端口冲突。使用 `docker compose stop` 暂停。

## 源码启动

需要 Python 3.12、uv、Node.js 22.12+ 和 npm。以下命令均在仓库根目录执行。

```sh
uv sync --locked
npm ci --prefix frontend
npm run build --prefix frontend
uv run python app.py
```

访问 http://127.0.0.1:8312/ 。用 /docs 查看接口，/health 检查服务，/v3 访问旧工作台。未构建前端时首页自动回退到旧版。前端开发时可另开终端运行 `npm run dev --prefix frontend`，通过本机代理访问默认端口。

### 从 3.1 升级

原有本机 SQLite 路径和 API 保持不变。可在 .env 指定 DATA_DIR。切换前请先备份数据库，避免两个进程同时写入。历史对话由浏览器保存，新界面使用独立的会话键。旧版文件与说明保存在 frontend/legacy、backend/app/legacy 和 docs/v3。

### 离线复测

```sh
uv run python -m evaluation.measure_local
```

每次在系统临时目录使用独立的 SQLite 文件。在线模式将检索词发送到外部服务。可以配置 BRAVE_SEARCH_API_KEY。摘要和引用编号仍需要人工核实。

## 系统流程

```mermaid
flowchart TD
  UI[Vue 3 调研工作台] --> API[FastAPI]
  API --> Jobs[任务与版本校验]
  Jobs <--> DB[(SQLite 检查点)]
  Jobs --> Plan[规划] --> Review[人工确认或自动推进]
  Review --> MCP[MCP 采集]
  MCP --> Sources[网址与 DOI 去重]
  Sources --> Check[证据审核]
  Check -->|证据不足且尚未补搜| Extra[补搜一次] --> Check
  Check -->|完成审核| Report[整理报告与引用]
  Report -->|SSE| UI
```

- `backend/app/api/v1` 处理请求与 SSE，`schemas` 定义输入，`core` 管理配置、日志和异常。
- `backend/app/services` 组织业务操作，`repositories` 封装 SQLite 读写。
- `backend/app/agents` 划分规划、检索、证据审核与写作职责。
- `backend/app/graph` 定义 LangGraph 状态、节点、条件边和检查点。
- `backend/app/mcp` 负责 stdio 通信，`tools` 封装网页搜索、Crossref 和来源去重。
- `backend/app/integrations` 对接模型，`prompts` 保存提示模板。
- `frontend/src` 包含 Vue 组件、业务状态和 TypeScript 请求客户端。
- `backend/tests` 区分单元和集成测试，`evaluation` 保存评测脚本和数据。

## 质量检查

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
npm run build --prefix frontend
```

## 本机实测

预热后串行执行 10 轮固定主题。每轮都检查三条来源、非空报告及从 SQLite 重新读取的检查点版本。10 轮均通过。全程耗时中位数 2335.38 ms，P95 为 2764.05 ms。采集阶段中位数 2251.28 ms，包含 MCP 进程启动。未测联网检索、模型调用或宕机恢复。

[逐次数据](evaluation/measurements-v4.json) · Windows / Python 3.12.10，核心函数计时，P95 使用最近秩法。这组小样本只适合本机对照。

## 使用范围

仅供本机单用户使用，未提供账号认证。默认示例无需密钥。需要模型时在本机 .env 设置 DEEPSEEK_API_KEY 和 DEEPSEEK_MODEL，重启并勾选模型。相关内容会发送到外部服务且可能计费，请勿提交敏感资料。
