# DeepScout 4.0

[中文](README.md) · [Screen recording](docs/demo-v4.mp4) · [OpenAPI](docs/openapi.json) · [Measurements](evaluation/measurements-v4.json)

Run a resumable LangGraph research workflow with MCP tools, human review and SQLite checkpoints.

![Workbench](docs/workbench.jpg)

## Run

Start with `docker compose up -d --build` and visit http://127.0.0.1:18312/. Docker uses a separate named volume. For development install Python 3.12, uv and Node.js 22.12+.

```sh
uv sync --locked
npm ci --prefix frontend
npm run build --prefix frontend
uv run pytest -q
uv run python app.py
```

Open http://127.0.0.1:8312/. The FastAPI server exposes /health, /docs and the previous UI at /v3. Vue components and composables live under frontend/src. See backend/app for the HTTP layer, domain services, repositories, prompts and integrations.

## Privacy

This is an unauthenticated local application. Use loopback only. The offline example requires no key. Enabling DeepSeek submits prompts and selected evidence to an external service and may incur costs. Store secrets only in a local .env file.
