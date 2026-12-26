import os

from fastapi.responses import StreamingResponse

from backend.app.core.config import settings
from backend.app.core.http import STREAM, create, events
from backend.app.legacy import application as app
from backend.app.legacy import workflow
from backend.app.schemas.requests import Plan, Resume
from backend.app.services import research as engine

api = create(
    "DeepScout",
    {
        "/v3": "desk.html",
        "/desk.js": "desk.js",
        "/v1": "index.html",
        "/v2": "studio.html",
    },
    2000000,
)


def run_stage(data, runner=engine.command):
    def send(push):
        def emit(stage, message, **fields):
            push(dict(stage=stage, message=message, **fields))

        try:
            result = runner(data, emit)
            emit("完成", "已完成", result=result)
        except ValueError as exc:
            emit("错误", str(exc))

    return events(send)


@api.get("/api/jobs", tags=["research"])
def jobs():
    """读取本机任务列表与可用模式。"""
    return engine.command({"op": "list"})


@api.get("/api/jobs/{job_id}", tags=["research"])
def snapshot(job_id: str):
    """打开最近提交的检查点。"""
    return engine.command({"op": "open", "id": job_id})


@api.post("/api/jobs", tags=["research"], response_class=StreamingResponse, responses=STREAM)
def plan(req: Plan):
    """创建任务并只执行规划阶段，末帧包含任务 ID 和版本。"""
    return run_stage(dict(op="start", **req.model_dump()))


@api.post(
    "/api/jobs/{job_id}/next", tags=["research"], response_class=StreamingResponse, responses=STREAM
)
def advance(job_id: str, req: Resume):
    """按版本推进一个阶段。next 为空时任务已完成。"""
    return run_stage(dict(op="next", id=job_id, **req.model_dump(exclude_none=True)))


@api.get("/status", include_in_schema=False)
def status():
    return {
        "ai": bool(os.environ.get("DEEPSEEK_API_KEY", settings.deepseek_api_key.get_secret_value()))
    }


@api.post("/jobs", include_in_schema=False)
def legacy_jobs(data: dict):
    if data.get("op") not in ("list", "open"):
        raise ValueError("请使用 list 或 open")
    return engine.command(data)


@api.post("/step", include_in_schema=False)
def legacy_step(data: dict):
    return run_stage(data)


@api.post("/research", include_in_schema=False)
def research(data: dict):
    return run_stage(data, workflow.run)


@api.post("/", include_in_schema=False)
def legacy(data: dict):
    return app.action(data)
