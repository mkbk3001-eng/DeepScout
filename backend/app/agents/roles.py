"""Role-specific model calls. The public research API sees only search terms."""

import json
import re

from backend.app.core.prompts import prompt
from backend.app.integrations.agent_client import call

SAMPLE_TERMS = [
    "dense passage retrieval",
    "retrieval augmented generation",
    "BEIR retrieval benchmark",
]


def clean_terms(value):
    terms = list(dict.fromkeys(s.strip() for s in value.splitlines() if s.strip()))
    if not 1 <= len(terms) <= 4 or any(len(t) > 160 for t in terms):
        raise ValueError("请填写 1 到 4 个方向，每行最多 160 字。")
    return terms


def plan(topic, ai, sample):
    if sample:
        return SAMPLE_TERMS, 0
    if ai:
        text, count = call(
            "规划员",
            prompt("plan"),
            topic,
        )
        return clean_terms(re.sub(r"(?m)^[\d.*\- )]+", "", text)), count
    seed = topic.strip(" ?？")[:100]
    if "RAG" in topic.upper() or "检索增强生成" in topic:
        seed = "retrieval augmented generation"
    return [seed + " " + suffix for suffix in ("methods", "evaluation benchmark", "limitations")], 0


def review(topic, refs):
    raw, cost = call(
        "证据审核员",
        prompt("review"),
        dict(topic=topic, sources=refs),
    )
    try:
        obj = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
        allowed = {r["id"] for r in refs}
        ids = [x for x in obj["ids"] if type(x) is int and x in allowed]
        return ids, str(obj["limits"])[:500], cost
    except Exception as exc:
        raise ValueError("审核结果格式无效") from exc


def write(topic, refs, limits):
    text, cost = call(
        "报告撰写员",
        prompt("write"),
        dict(topic=topic, sources=refs, limits=limits),
    )
    cited = set(map(int, re.findall(r"\[(\d+)\]", text)))
    if not cited or not cited.issubset({r["id"] for r in refs}):
        raise ValueError("引用编号异常，已回退到原始资料。")
    return text, cost
