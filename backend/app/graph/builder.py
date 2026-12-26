from langgraph.graph import END, START, StateGraph

from backend.app.graph.edges import after_review
from backend.app.graph.nodes import make_nodes
from backend.app.graph.state import STAGES, Research


def build(saver, emit, dispatch):
    plan, retrieve, check, write = make_nodes(emit, dispatch)
    g = StateGraph(Research)
    g.add_node("plan", plan)
    g.add_node("collect", lambda s: retrieve(s, False))
    g.add_node("check", check)
    g.add_node("extend", lambda s: retrieve(s, True))
    g.add_node("write", write)
    g.add_edge(START, "plan")
    g.add_edge("plan", "collect")
    g.add_edge("collect", "check")
    g.add_conditional_edges("check", after_review)
    g.add_edge("extend", "check")
    g.add_edge("write", END)
    return g.compile(checkpointer=saver, interrupt_after=list(STAGES))
