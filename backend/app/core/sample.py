TOPIC = "RAG 与稠密检索如何配合？"
SAMPLE = [
    (
        "DPR · Karpukhin 等，2020",
        "使用两个编码器分别表示问题和段落，通过向量相似度寻找候选段落。",
        "https://aclanthology.org/2020.emnlp-main.550/",
    ),
    (
        "RAG · Lewis 等，2020",
        "将参数化生成模型与外部文档索引结合，检索结果作为生成依据。",
        "https://arxiv.org/abs/2005.11401",
    ),
    (
        "BEIR · Thakur 等，2021",
        "跨领域评测显示 BM25 是有竞争力的基线，选择检索方法需要考虑数据领域。",
        "https://arxiv.org/abs/2104.08663",
    ),
]
