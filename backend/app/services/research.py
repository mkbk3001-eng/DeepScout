"""Durable graph. Each request advances one stage and commits its checkpoint."""

import asyncio
import os
import sqlite3
import threading
import uuid
from contextlib import closing

from langgraph.checkpoint.sqlite import SqliteSaver

import backend.app.agents.roles as agents
import backend.app.mcp.client as bridge
from backend.app.core.config import DATA, settings
from backend.app.core.sample import TOPIC
from backend.app.graph.builder import build
from backend.app.graph.checkpoint import current
from backend.app.graph.state import SOURCES, STAGES
from backend.app.repositories.jobs import initialize, save
from backend.app.tools.source_filter import relevant as relevant

DB = DATA / "research.sqlite3"
LOCK = threading.Lock()


def dispatch(jobs, record):
    return asyncio.run(bridge.batch(jobs, record))


def command(data, emit=lambda *a: None):
    op = data.get("op")
    with closing(sqlite3.connect(DB, timeout=20, check_same_thread=False)) as db:
        initialize(db)
        if op == "list":
            return dict(
                ai=bool(
                    os.environ.get("DEEPSEEK_API_KEY", settings.deepseek_api_key.get_secret_value())
                ),
                topic=TOPIC,
                stages=STAGES,
                jobs=[
                    dict(id=i, topic=q, stamp=t, stage=s)
                    for i, q, t, s in db.execute(
                        "SELECT * FROM jobs ORDER BY stamp DESC,rowid DESC"
                    )
                ],
            )
        job = uuid.uuid4().hex if op == "start" else str(data.get("id", ""))
        config = {"configurable": {"thread_id": job}}
        graph = build(SqliteSaver(db), emit, dispatch)
        if op == "open":
            return current(graph, config)
        if not LOCK.acquire(blocking=False):
            raise ValueError("已有阶段在执行，请稍后继续。")
        try:
            if op == "start":
                topic = str(data.get("q", "")).strip()
                src = data.get("source")
                if (
                    src not in SOURCES
                    or not 1 <= len(topic) <= 180
                    or (src == "demo" and topic != TOPIC)
                ):
                    raise ValueError("请检查研究主题和来源模式。")
                ai = data.get("ai") is True
                if ai and not os.environ.get(
                    "DEEPSEEK_API_KEY", settings.deepseek_api_key.get_secret_value()
                ):
                    raise ValueError("未配置 DeepSeek，请关闭模型选项。")
                raw = str(data.get("terms", "")).strip()
                terms = agents.clean_terms(raw) if raw and src != "demo" else []
                seed = dict(topic=topic, terms=terms, source=src, ai=ai, round=0)
            elif op == "next":
                state = current(graph, config)
                if not state["next"] or state["revision"] != data.get("revision"):
                    raise ValueError("检查点已变化，请重新打开本机任务。")
                if state["ai"] and not os.environ.get(
                    "DEEPSEEK_API_KEY", settings.deepseek_api_key.get_secret_value()
                ):
                    raise ValueError("恢复此任务需要配置 DeepSeek。")
                if state["next"] == "collect" and state["source"] != "demo" and "terms" in data:
                    terms = agents.clean_terms(data["terms"])
                    if terms != state["terms"]:
                        log = state["log"] + [dict(stage="人工调整", message=" · ".join(terms))]
                        graph.update_state(config, {"terms": terms, "log": log}, as_node="plan")
                seed = None
            else:
                raise ValueError("不支持的操作。")
            graph.invoke(seed, config, durability="sync")
            result = current(graph, config)
            save(db, job, result)
            return result
        finally:
            LOCK.release()
