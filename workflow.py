"""DeepScout 2. Each graph invocation owns its progress callback."""
import sys
import time
import html
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import TypedDict
from urllib.parse import urlencode,quote
from urllib.request import urlopen
from common import ROOT
import agents
from app import TOPIC,SAMPLE

sys.path.insert(0,str(ROOT/'.runtime'))
sys.path.insert(0,str(ROOT/'.v3lib'))
from langgraph.graph import StateGraph, START, END


def search(term):
    for attempt,filtered in enumerate((True,True,False)):
        if attempt:
            time.sleep(0.6*attempt)
        params = {'query.bibliographic':term,'rows':4,'select':'title,DOI,abstract,published'}
        if filtered:
            params['filter']='has-abstract:true'
        url='https://api.crossref.org/works?'+urlencode(params)
        try:
            with urlopen(url,timeout=16) as response:
                items=json.load(response)['message']['items']
        except Exception:
            if filtered:
                continue
            raise
        hits=[]
        for item in items:
            doi=item.get('DOI','').strip().lower()
            if not doi.startswith('10.') or not item.get('title'):
                continue
            title=html.unescape(re.sub('<[^>]*>','',item['title'][0]))[:300]
            text=html.unescape(re.sub('<[^>]*>',' ',item.get('abstract') or ''))
            year=item.get('published',{}).get('date-parts',[[None]])[0][0]
            hits.append(dict(title=title,body=' '.join(text.split())[:1200],
                             url='https://doi.org/'+quote(doi,safe='/'),year=year))
        if hits:
            return hits
    return []


class State(TypedDict,total=False):
    topic:str
    terms:list
    groups:list
    refs:list
    selected:list
    warnings:list
    limits:str
    answer:str
    tokens:int
    mode:str


def run(data,emit):
    topic=str(data.get('q','')).strip()
    if not 1<=len(topic)<=180:
        raise ValueError('主题长度应为 1 至 180 字。')
    sample=not data.get('online')
    ai=bool(data.get('ai'))
    if sample and topic!=TOPIC:
        raise ValueError('自定义主题请启用联网检索。')
    if ai and not os.getenv('DEEPSEEK_API_KEY'):
        raise ValueError('未配置密钥，请关闭 DeepSeek 或配置 .env 后重启。')

    def planner(state):
        emit('规划','检查研究方向')
        if not sample and data.get('terms','').strip():
            terms=agents.clean_terms(data['terms'])
            cost=0
        else:
            terms,cost=agents.plan(topic,ai,sample)
        emit('计划',' · '.join(terms),terms=terms,tokens=cost)
        return dict(terms=terms,tokens=cost)

    def collect(state):
        terms=state['terms']
        groups=[[] for _ in terms]
        warnings=[]
        def worker(i):
            if sample:
                t,b,u=SAMPLE[i]
                return [dict(title=t,body=b,url=u,year=None)]
            return search(terms[i])
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures={pool.submit(worker,i):i for i in range(len(terms))}
            emit('检索',f'{len(terms)} 个方向并行执行')
            for f in as_completed(futures):
                i=futures[f]
                try:
                    groups[i]=f.result()
                    status=f'{len(groups[i])} 篇'
                    if not groups[i]:
                        warnings.append(terms[i]+' 无结果')
                except Exception:
                    status='连接失败'
                    warnings.append(terms[i]+' 检索失败')
                emit('检索',terms[i]+' · '+status)
        if not any(groups):
            raise ValueError('所有方向均未取得资料，检查网络或修改关键词再试。')
        return dict(groups=groups,warnings=warnings)

    def audit(state):
        sources={}
        for term,group in zip(state['terms'],state['groups']):
            for item in group:
                key=item['url'].casefold()
                ref=sources.setdefault(key,dict(**item,id=len(sources)+1,terms=[]))
                if len(item['body'])>len(ref['body']):
                    ref['body']=item['body']
                ref['terms'].append(term)
        refs=list(sources.values())
        valid=[r for r in refs if r['body']]
        emit('审核',f'{sum(map(len,state["groups"]))} 条记录 → {len(refs)} 个来源 · {len(valid)} 条有正文材料')
        limits='仅依据预置论文笔记，未核验全文。' if sample else '仅有摘要节选或题名，未核验全文。'
        warnings=list(state['warnings'])
        tokens=state['tokens']
        if ai and valid:
            try:
                ids,notes,used=agents.review(topic,valid)
                valid=[r for r in valid if r['id'] in ids]
                tokens+=used
                limits+=' '+notes
                emit('审核',f'DeepSeek 选中 {len(valid)} 个来源')
            except ValueError as exc:
                warnings.append(str(exc)+'，未执行模型写作。')
                valid=[]
        for r in refs:
            r['selected']=r in valid
        return dict(refs=refs,selected=valid,limits=limits,tokens=tokens,warnings=warnings)

    def writer(state):
        refs=state['selected']
        tokens=state['tokens']
        warnings=list(state['warnings'])
        emit('写作','整理证据与引用')
        mode='资料整理'
        if not refs:
            text='缺少通过审核的摘要，暂不生成结论。请查阅来源或调整检索方向。'
        elif sample:
            text='DPR 将问题和段落编码为向量来筛选候选文本 [1]。RAG 将检索到的内容交给生成模型作为回答依据 [2]。\n\n评估建议\n用同一批问题对比稠密检索和 BM25，在目标领域检验召回效果 [3]。'
            mode='预置示例'
        else:
            text='资料摘录 · 未进行模型综合\n\n'+'\n\n'.join(f"[{r['id']}] {r['title']}\n{r['body'][:300]}…" for r in refs)
        if ai and refs:
            try:
                text,used=agents.write(topic,refs,state['limits'])
                tokens+=used
                mode='DeepSeek 综合'
            except ValueError as exc:
                warnings.append(str(exc))
                mode='资料整理'
                text='\n\n'.join(f"[{r['id']}] {r['body'][:300]}" for r in refs)
        return dict(answer=text,mode=mode,tokens=tokens,warnings=warnings)

    graph=StateGraph(State)
    prev=START
    stages=[planner] if data.get('planOnly') else [planner,collect,audit,writer]
    for fn in stages:
        graph.add_node(fn.__name__,fn)
        graph.add_edge(prev,fn.__name__)
        prev=fn.__name__
    graph.add_edge(prev,END)
    result=graph.compile().invoke({'topic':topic})
    return {k:v for k,v in result.items() if k not in ('groups','selected')}

