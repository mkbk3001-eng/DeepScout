from typing import TypedDict

STAGES = {
    "plan": "生成计划",
    "collect": "检索",
    "check": "审核与反思",
    "extend": "补充检索",
    "write": "撰写报告",
}
SOURCES = {
    "demo": ["sample_notes"],
    "papers": ["search_papers"],
    "web": ["search_web"],
    "both": ["search_web", "search_papers"],
}


class Research(TypedDict, total=False):
    topic: str
    source: str
    ai: bool
    terms: list
    tokens: int
    batches: list
    refs: list
    gaps: list
    warnings: list
    supplement: list
    round: int
    limits: str
    answer: str
    mode: str
    log: list
