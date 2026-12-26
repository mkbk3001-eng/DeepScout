from backend.app.graph.state import Research


def after_review(state: Research) -> str:
    return "extend" if state["supplement"] else "write"
