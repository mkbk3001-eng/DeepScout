import backend.app.agents.roles as agents
from backend.app.core.prompts import prompt
from backend.app.tools.source_filter import combine, relevant


def reflect(state, refs):
    """Choose a single extra search for directions with insufficient coverage."""
    gaps = []
    for term in state["terms"]:
        matches = [
            r
            for r in refs
            if r["selected"] and term in r["terms"] and (state["ai"] or relevant(term, r))
        ]
        if len(matches) < 2:
            gaps.append(term)
    if state["source"] == "demo" or state["round"] or not gaps:
        return gaps, [], 0
    suggestions = []
    cost = 0
    if state["ai"]:
        try:
            text, cost = agents.call(
                "补搜规划员",
                prompt("extend"),
                dict(topic=state["topic"], gaps=gaps),
            )
            suggestions = agents.clean_terms(text)
        except ValueError:
            suggestions = []
    extra = []
    for i, term in enumerate(gaps):
        jobs = [j for j in state["batches"] if j["term"] == term]
        weakest = min(jobs, key=lambda j: sum(bool(x["body"]) for x in j["items"]))
        suffix = " survey" if weakest["tool"] == "search_papers" else " examples"
        query = suggestions[i] if i < len(suggestions) else term[:145] + suffix
        if any(j["query"] == query for j in jobs):
            query = term[:145] + suffix
        extra.append(dict(tool=weakest["tool"], query=query, term=term))
    return gaps, extra, cost


def check(s, note):
    refs = combine(s["batches"])
    valid = [r for r in refs if r["body"].strip()]
    tokens = s["tokens"]
    limits = (
        "预置论文笔记，仅用于流程演示。"
        if s["source"] == "demo"
        else "仅使用搜索摘要和论文元数据，未核验全文。"
    )
    if s["ai"] and valid:
        # Bound model input, favor sources that cover several directions.
        candidates = sorted(valid, key=lambda r: len(r["terms"]), reverse=True)[:24]
        ids, notes, used = agents.review(s["topic"], candidates)
        valid = [r for r in candidates if r["id"] in ids]
        limits += " " + notes
        tokens += used
    elif s["source"] != "demo":
        valid = [r for r in valid if any(relevant(t, r) for t in r["terms"])]
        limits += " 使用关键词覆盖率初筛，不能替代人工核实。"
    for r in refs:
        r["selected"] = r in valid
    gaps, extra, cost = reflect(s, refs)
    if s["source"] == "demo":
        gaps = []
    if gaps and not extra:
        limits += " 证据不足的方向：" + "、".join(gaps) + "。"
    msg = f"{len(refs)} 个独立来源，{len(valid)} 条可用。"
    if extra:
        msg += f"{len(extra)} 个方向少于两条证据，安排一轮补搜。"
    elif gaps:
        msg += "已达补搜上限，保留证据不足提示。"
    else:
        msg += "无需补搜。"
    return dict(
        refs=refs,
        gaps=gaps,
        supplement=extra,
        tokens=tokens + cost,
        limits=limits,
        log=note(s, "反思", msg),
    )
