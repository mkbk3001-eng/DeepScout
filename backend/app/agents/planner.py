import backend.app.agents.roles as agents
from backend.app.core.prompts import prompt


def initial_queries(topic, ai, source, terms):
    if source == "demo":
        return list(agents.SAMPLE_TERMS), 0
    if terms:
        return terms, 0
    if source == "papers":
        return agents.plan(topic, ai, False)
    if ai:
        text, cost = agents.call(
            "检索规划员",
            prompt("search"),
            topic,
        )
        return agents.clean_terms(text), cost
    return [topic[:150], topic[:135] + " official documentation", topic[:135] + " case study"], 0
