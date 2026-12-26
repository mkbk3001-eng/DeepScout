import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

from backend.app.core.sample import SAMPLE
from backend.app.core.sample import TOPIC as TOPIC
from backend.app.integrations.deepseek import generate


def search(term):
    url = "https://api.crossref.org/works?" + urlencode({"query.bibliographic": term, "rows": 4})
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            items = json.load(response)["message"]["items"]
        return [
            (
                x["title"][0],
                re.sub("<[^>]*>", "", x.get("abstract", "无摘要，仅供查阅题名"))[:750],
                "https://doi.org/" + x["DOI"],
            )
            for x in items
            if x.get("title") and x.get("DOI")
        ]
    except Exception:
        return []


def action(data):
    q = data["q"].strip()
    terms = [s.strip() for s in data["terms"].splitlines() if s.strip()]
    if not q or not 1 <= len(terms) <= 4:
        raise ValueError("请填写主题和 1 至 4 个检索方向")
    if data.get("online"):
        with ThreadPoolExecutor(4) as pool:
            groups = list(pool.map(search, terms))
        sources = {url: (title, body) for group in groups for title, body, url in group}
        coverage = " · ".join(f"{term} ({len(group)})" for term, group in zip(terms, groups))
    else:
        if q != TOPIC:
            raise ValueError("离线资料只覆盖示例主题，请开启联网或恢复示例")
        sources = {url: (title, body) for title, body, url in SAMPLE}
        coverage = "固定示例 · 3 篇论文摘要笔记"
    if not sources:
        raise ValueError("Crossref 未返回资料，请检查网络或换用英文关键词")
    refs = [dict(title=t, body=b, url=u) for u, (t, b) in sources.items()]
    evidence = "\n\n".join(f"[{i}] {r['title']}\n{r['body']}" for i, r in enumerate(refs, 1))
    summary = "DPR 负责从索引取回候选段落 [1]，RAG 将这些段落用于生成 [2]。上线前可用 BM25 做对照，检查目标领域的召回效果 [3]。"
    result = generate(
        "按以下方向撰写简短调研报告，分为发现与局限。" + q + "\n" + "\n".join(terms),
        evidence,
        "资料摘录\n" + evidence if data.get("online") else summary,
        data.get("ai"),
    )
    return dict(
        answer=f"{coverage}\n去重后 {len(refs)} 个来源 · 未核验全文\n\n" + result, refs=refs
    )
