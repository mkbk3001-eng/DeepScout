# DeepScout 3.1

[Screen recording · 25s](live.mp4) · [Silent interface tour](demo.mp4) · [Raw timings](measurements.json) · [Benchmark methodology](README.md)

![Architecture](architecture.svg)

Windows / Python 3.12.10, warm local runs without network or model API calls. All ten offline runs restored the final checkpoint. Median duration was 1.69 s including MCP startup.

[中文](README.md) · [API examples](API.md) · [OpenAPI](openapi.json)

Plan a research task, review search terms, gather sources through MCP and resume a LangGraph workflow from SQLite checkpoints. Demo mode uses three fixed paper notes. Web and paper search share queries with external providers. Search summaries and citation numbers require human verification.

## Run locally

Use an activated Python 3.12 virtual environment in this directory.

```sh
python -m pip install -r requirements.txt
python -B -m unittest discover -v
python app.py
```

Open http://127.0.0.1:8312/ or visit /docs for the HTTP API. Check /health for process status.

## Docker

Run `docker compose up -d --build` and open http://127.0.0.1:18312/. The container uses a separate named volume for SQLite. Run `docker compose stop` to pause it.

## Privacy

Local single-user prototype without authentication. Keep it on loopback. The demo runs without an API key. For optional generation, set DEEPSEEK_API_KEY in a local .env file and restart. Enabling AI sends prompts and selected evidence to DeepSeek and may incur charges. Never commit secrets or personal data.
