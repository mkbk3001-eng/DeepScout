"""Local HTTP boundary shared by the standalone service and its tests."""

import json
import logging
import time
from queue import Queue
from threading import Thread

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.app.core.config import ROOT, settings

log = logging.getLogger("uvicorn.error")
STREAM = {
    200: {
        "content": {"text/event-stream": {"schema": {"type": "string"}}},
        "description": "UTF-8 server-sent events, one JSON object per frame.",
    }
}


def events(produce):
    messages = Queue()

    def worker():
        try:
            produce(messages.put)
        except Exception:
            log.exception("Stream failed")
            messages.put(
                {"stage": "错误", "message": "执行失败，请重新打开任务。", "error": "执行中断"}
            )
        finally:
            messages.put(None)

    def frames():
        Thread(target=worker, daemon=True).start()
        while (item := messages.get()) is not None:
            yield "data: " + json.dumps(item, ensure_ascii=False) + "\n\n"

    return StreamingResponse(
        frames(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


def create(name, assets, max_bytes):
    api = FastAPI(title=name, version="4.0.0", description="单用户本机服务 · Local workspace")
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @api.middleware("http")
    async def local_boundary(request: Request, call_next):
        if request.method == "POST":
            origin = request.headers.get("origin")
            if origin and origin != "http://" + request.headers.get("host", ""):
                return JSONResponse({"error": "仅接受本站请求"}, 403)
            if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
                return JSONResponse({"error": "请提交 JSON"}, 415)
            length = request.headers.get("content-length", "")
            if not length.isdecimal() or len(length) > 10 or int(length) > max_bytes:
                return JSONResponse({"error": "请求过大或缺少长度"}, 413)
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Response-Start-Ms"] = str(
            round((time.perf_counter() - start) * 1000, 1)
        )
        return response

    from backend.app.core.exceptions import register

    register(api)

    @api.get("/health", tags=["service"])
    def health():
        return {"service": name, "status": "ok", "version": api.version}

    def view(file):
        def page():
            return FileResponse(
                (
                    ROOT / "evaluation" / file
                    if file == "results.json"
                    else ROOT / "frontend/legacy" / file
                ),
                headers={"Cache-Control": "no-cache"},
            )

        return page

    for path, file in assets.items():
        api.add_api_route(path, view(file), methods=["GET"], include_in_schema=False)
    dist = ROOT / "frontend/dist"
    if (dist / "assets").exists():
        api.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @api.get("/index.html", include_in_schema=False)
    @api.get("/", include_in_schema=False)
    def home():
        page = dist / "index.html"
        return FileResponse(
            page if page.exists() else ROOT / "frontend/legacy" / assets["/v3"],
            headers={"Cache-Control": "no-cache"},
        )

    return api


def launch(api, port):
    import uvicorn

    uvicorn.run(api, host=settings.bind_host, port=port, proxy_headers=False, access_log=False)
