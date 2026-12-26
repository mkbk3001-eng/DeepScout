from backend.app.agents import researcher, reviewer, writer
from backend.app.agents.planner import initial_queries


def make_nodes(emit, dispatch):
    def note(s, stage, msg):
        emit(stage, msg)
        return s.get("log", []) + [dict(stage=stage, message=msg)]

    def plan(s):
        terms, cost = initial_queries(s["topic"], s["ai"], s["source"], s["terms"])
        return dict(terms=terms, tokens=cost, log=note(s, "规划", " · ".join(terms)))

    def retrieve(s, more):
        return researcher.retrieve(s, more, dispatch, emit, note)

    def check(s):
        return reviewer.check(s, note)

    def write(s):
        return writer.write(s, note)

    return plan, retrieve, check, write
