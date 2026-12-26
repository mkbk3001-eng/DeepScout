import os
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from common import generate, serve, json, urllib, re

TOPIC = 'RAG 与稠密检索如何配合？'
SAMPLE = [
 ('DPR · Karpukhin 等，2020','使用两个编码器分别表示问题和段落，通过向量相似度寻找候选段落。','https://aclanthology.org/2020.emnlp-main.550/'),
 ('RAG · Lewis 等，2020','将参数化生成模型与外部文档索引结合，检索结果作为生成依据。','https://arxiv.org/abs/2005.11401'),
 ('BEIR · Thakur 等，2021','跨领域评测显示 BM25 是有竞争力的基线，选择检索方法需要考虑数据领域。','https://arxiv.org/abs/2104.08663')]


def search(term):
    url = 'https://api.crossref.org/works?'+urlencode({'query.bibliographic':term,'rows':4})
    try:
        with urllib.request.urlopen(url,timeout=10) as response:
            items = json.load(response)['message']['items']
        return [(x['title'][0],re.sub('<[^>]*>','',x.get('abstract','无摘要，仅供查阅题名'))[:750],
                 'https://doi.org/'+x['DOI']) for x in items if x.get('title') and x.get('DOI')]
    except Exception:
        return []


def action(data):
    q = data['q'].strip()
    terms = [s.strip() for s in data['terms'].splitlines() if s.strip()]
    if not q or not 1 <= len(terms) <= 4:
        raise ValueError('请填写主题和 1 至 4 个检索方向')
    if data.get('online'):
        with ThreadPoolExecutor(4) as pool:
            groups = list(pool.map(search,terms))
        sources = {url:(title,body) for group in groups for title,body,url in group}
        coverage = ' · '.join(f'{term} ({len(group)})' for term,group in zip(terms,groups))
    else:
        if q!=TOPIC:
            raise ValueError('离线资料只覆盖示例主题，请开启联网或恢复示例')
        sources = {url:(title,body) for title,body,url in SAMPLE}
        coverage = '固定示例 · 3 篇论文摘要笔记'
    if not sources:
        raise ValueError('Crossref 未返回资料，请检查网络或换用英文关键词')
    refs = [dict(title=t,body=b,url=u) for u,(t,b) in sources.items()]
    evidence = '\n\n'.join(f"[{i}] {r['title']}\n{r['body']}" for i,r in enumerate(refs,1))
    summary = 'DPR 负责从索引取回候选段落 [1]，RAG 将这些段落用于生成 [2]。上线前可用 BM25 做对照，检查目标领域的召回效果 [3]。'
    result = generate('按以下方向撰写简短调研报告，分为发现与局限。'+q+'\n'+'\n'.join(terms),
                      evidence,'资料摘录\n'+evidence if data.get('online') else summary,data.get('ai'))
    return dict(answer=f'{coverage}\n去重后 {len(refs)} 个来源 · 未核验全文\n\n'+result, refs=refs)


if __name__ == '__main__' and os.getenv('LEGACY_HTTP') != '1':
    from api import start
    start()
elif __name__ == '__main__':
    import engine
    from workflow import run
    serve(8312,action,run,engine.command)
