from backend.app.graph.state import SOURCES


def retrieve(s, more, dispatch, emit, note):
    jobs = (
        s["supplement"]
        if more
        else [dict(tool=tool, query=t, term=t) for t in s["terms"] for tool in SOURCES[s["source"]]]
    )
    stage = "补搜" if more else "检索"
    log = note(s, stage, f"提交 {len(jobs)} 项 MCP 工具调用")

    def record(label, msg):
        log.append(dict(stage=label, message=msg))
        emit(label, msg)

    groups = dispatch(jobs, record)
    warnings = s.get("warnings", []) + [
        j["query"] + " · " + j["provider"] + " 请求失败" for j in groups if j["failed"]
    ]
    return dict(batches=s.get("batches", []) + groups, round=int(more), warnings=warnings, log=log)
