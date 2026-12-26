import backend.app.agents.roles as agents


def write(s, note):
    valid = [r for r in s["refs"] if r["selected"]]
    mode = "资料整理"
    tokens = s["tokens"]
    if not valid:
        answer = "没有足够的可用摘要，暂不生成结论。请调整主题或检索方向。"
    elif s["ai"]:
        answer, used = agents.write(s["topic"], valid, s["limits"])
        tokens += used
        mode = "DeepSeek 综合"
    elif s["source"] == "demo":
        mode = "离线示例"
        answer = "DPR 把问题和段落分别编码，在索引里查找相关文本 [1]。RAG 将候选文本作为生成答案的依据 [2]。\n\n评测建议\n使用同一批问题对比稠密检索与 BM25，观察目标领域的召回表现 [3]。"
    else:
        answer = "以下为来源摘录，未进行模型综合。\n\n" + "\n\n".join(
            f"[{r['id']}] {r['title']}\n{r['body'][:320]}" + ("…" if len(r["body"]) > 320 else "")
            for r in valid
        )
    return dict(answer=answer, tokens=tokens, mode=mode, log=note(s, "完成", mode))
