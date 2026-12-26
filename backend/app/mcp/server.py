"""DeepScout tools, exposed only via the local MCP stdio transport."""

import asyncio

from mcp.server.fastmcp import FastMCP

from backend.app.tools.search import collect

server = FastMCP("DeepScout")


@server.tool()
async def search_web(query: str) -> dict:
    """Search public web snippets, falling back to Wikipedia when unavailable."""
    return await asyncio.to_thread(collect, "web", query)


@server.tool()
async def search_papers(query: str) -> dict:
    """Search Crossref for papers and DOI records."""
    return await asyncio.to_thread(collect, "papers", query)


@server.tool()
async def sample_notes(query: str) -> dict:
    """Look up a bundled note without network access."""
    return await asyncio.to_thread(collect, "sample", query)


if __name__ == "__main__":
    server.run(transport="stdio")
