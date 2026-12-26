def current(graph, config):
    snap = graph.get_state(config)
    if not snap.values:
        raise ValueError("找不到对应任务。")
    result = {k: v for k, v in snap.values.items() if k != "batches"}
    result.update(
        id=config["configurable"]["thread_id"],
        next=snap.next[0] if snap.next else "",
        revision=snap.config["configurable"]["checkpoint_id"],
    )
    return result
