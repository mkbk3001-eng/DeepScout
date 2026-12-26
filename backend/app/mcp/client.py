import asyncio
import json
import os
import sys
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from backend.app.core.config import ROOT, settings


async def batch(jobs, notify):
    """One MCP handshake per batch, at most three tool calls at once."""
    env = (
        {
            "BRAVE_SEARCH_API_KEY": os.environ.get(
                "BRAVE_SEARCH_API_KEY", settings.brave_search_api_key.get_secret_value()
            )
        }
        if os.environ.get("BRAVE_SEARCH_API_KEY", settings.brave_search_api_key.get_secret_value())
        else {}
    )
    config = StdioServerParameters(
        command=sys.executable,
        args=["-B", "-m", "backend.app.mcp.server"],
        cwd=str(ROOT),
        env={**env, "MCP_ISOLATED": "1"},
    )
    gate = asyncio.Semaphore(3)
    async with stdio_client(config) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            allowed = {t.name for t in (await session.list_tools()).tools}
            if not all(j["tool"] in allowed for j in jobs):
                raise ValueError("工具未注册")
            notify("MCP", "已连接本机工具 · " + ", ".join(sorted(allowed)))

            async def call(job):
                async with gate:
                    name = job["tool"]
                    try:
                        result = await session.call_tool(
                            name,
                            {"query": job["query"]},
                            read_timeout_seconds=timedelta(seconds=65),
                        )
                        if result.isError:
                            raise RuntimeError()
                        payload = result.structuredContent or json.loads(result.content[0].text)
                        if "result" in payload:
                            payload = payload["result"]
                        items = payload["items"]
                        provider = payload["provider"]
                        notify(provider, job["query"] + f" · {len(items)} 条")
                        return dict(**job, provider=provider, items=items, failed=False)
                    except Exception:
                        notify(name, job["query"] + " · 请求失败")
                        return dict(**job, provider=name, items=[], failed=True)

            return await asyncio.gather(*(call(job) for job in jobs))
