"""Run from the project root. Writes JSON to stdout, leaving user data intact."""

import json
import math
import platform
import statistics
from pathlib import Path
from tempfile import gettempdir
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

import backend.app.legacy.application as app
import backend.app.services.research as engine


def measure(fn):
    begin = perf_counter()
    result = fn()
    return result, round((perf_counter() - begin) * 1000, 2)


def stats(values):
    return dict(
        n=len(values),
        median=round(statistics.median(values), 2),
        p95=sorted(values)[math.ceil(0.95 * len(values)) - 1],
        ms=values,
    )


report = dict(platform=platform.system(), python=platform.python_version())


def run():
    state, elapsed = measure(lambda: engine.command(dict(op="start", source="demo", q=app.TOPIC)))
    timing = {"plan": elapsed}
    while state["next"]:
        step = state["next"]
        state, elapsed = measure(
            lambda: engine.command(dict(op="next", id=state["id"], revision=state["revision"]))
        )
        timing[step] = elapsed
    assert len(state["refs"]) == 3 and state["answer"]
    restored = engine.command(dict(op="open", id=state["id"]))
    assert restored["revision"] == state["revision"]
    return timing


path = Path(gettempdir()) / ("scout-bench-" + uuid4().hex + ".sqlite3")
with patch.object(engine, "DB", path):
    run()
    samples = [measure(run) for i in range(10)]
report["total"] = stats([ms for _, ms in samples])
report["stages"] = [timing for timing, _ in samples]
print(json.dumps(report, indent=2))
