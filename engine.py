"""Durable graph. Each request advances one stage and commits its checkpoint."""
import asyncio
import json
import os
import re
import sqlite3
import threading
import uuid
from contextlib import closing
from typing import TypedDict
from urllib.parse import urlsplit
import bridge
from common import ROOT
import agents
from app import TOPIC
from langgraph.graph import StateGraph,START,END
from langgraph.checkpoint.sqlite import SqliteSaver

DB=ROOT/os.getenv('DATA_DIR','.')/'research.sqlite3'
LOCK=threading.Lock()
STAGES={'plan':'生成计划','collect':'检索','check':'审核与反思','extend':'补充检索','write':'撰写报告'}
SOURCES={'demo':['sample_notes'],'papers':['search_papers'],'web':['search_web'],'both':['search_web','search_papers']}


class Research(TypedDict,total=False):
    topic:str
    source:str
    ai:bool
    terms:list
    tokens:int
    batches:list
    refs:list
    gaps:list
    warnings:list
    supplement:list
    round:int
    limits:str
    answer:str
    mode:str
    log:list


def combine(batches):
    sources={}
    for group in batches:
        for item in group['items']:
            url=item['url']
            if urlsplit(url).scheme not in ('https','http') or not urlsplit(url).hostname:
                continue
            key=url.lower() if url.startswith('https://doi.org/') else url.rstrip('/')
            if key not in sources:
                sources[key]=dict(**item,id=len(sources)+1,terms=[],provider=group['provider'])
            ref=sources[key]
            if group['term'] not in ref['terms']:
                ref['terms'].append(group['term'])
            if len(ref['body'])<len(item['body']):
                ref['body']=item['body']
    return list(sources.values())


def initial_queries(topic,ai,source,terms):
    if source=='demo':
        return list(agents.SAMPLE_TERMS),0
    if terms:
        return terms,0
    if source=='papers':
        return agents.plan(topic,ai,False)
    if ai:
        text,cost=agents.call('检索规划员','围绕主题输出三行相互补充的搜索短语，不要编号。综合检索兼顾中英文。',topic)
        return agents.clean_terms(text),cost
    return [topic[:150],topic[:135]+' official documentation',topic[:135]+' case study'],0


def relevant(term,ref):
    def terms(text):
        words=set(re.findall(r'(?=([一-鿿]{2}))',text.lower()))
        return (words | set(re.findall('[a-z0-9]+',text.lower()))) - {
            '', 'a','an','the','of','and','for','in','official','documentation','examples','case','study'}
    keys=terms(term)
    words=terms(ref['title']+' '+ref['body'])
    return not keys or len(keys & words)>=max(1,(len(keys)*3+4)//5)


def reflect(state,refs):
    """Choose a single extra search for directions with insufficient coverage."""
    gaps=[]
    for term in state['terms']:
        matches=[r for r in refs if r['selected'] and term in r['terms'] and
                 (state['ai'] or relevant(term,r))]
        if len(matches)<2:
            gaps.append(term)
    if state['source']=='demo' or state['round'] or not gaps:
        return gaps,[],0
    suggestions=[]
    cost=0
    if state['ai']:
        try:
            text,cost=agents.call('补搜规划员','每个证据不足的方向改写一个更具体的检索短语。逐行输出，顺序保持一致，不加解释。',
                                  dict(topic=state['topic'],gaps=gaps))
            suggestions=agents.clean_terms(text)
        except ValueError:
            suggestions=[]
    extra=[]
    for i,term in enumerate(gaps):
        jobs=[j for j in state['batches'] if j['term']==term]
        weakest=min(jobs,key=lambda j:sum(bool(x['body']) for x in j['items']))
        suffix=' survey' if weakest['tool']=='search_papers' else ' examples'
        query=suggestions[i] if i<len(suggestions) else term[:145]+suffix
        if any(j['query']==query for j in jobs):
            query=term[:145]+suffix
        extra.append(dict(tool=weakest['tool'],query=query,term=term))
    return gaps,extra,cost


def build(saver,emit):
    def note(s,stage,msg):
        emit(stage,msg)
        return s.get('log',[])+[dict(stage=stage,message=msg)]

    def plan(s):
        terms,cost=initial_queries(s['topic'],s['ai'],s['source'],s['terms'])
        return dict(terms=terms,tokens=cost,log=note(s,'规划',' · '.join(terms)))

    def retrieve(s,more):
        jobs=s['supplement'] if more else [dict(tool=tool,query=t,term=t)
              for t in s['terms'] for tool in SOURCES[s['source']]]
        stage='补搜' if more else '检索'
        log=note(s,stage,f'提交 {len(jobs)} 项 MCP 工具调用')
        def record(label,msg):
            log.append(dict(stage=label,message=msg))
            emit(label,msg)
        groups=dispatch(jobs,record)
        warnings=s.get('warnings',[])+[j['query']+' · '+j['provider']+' 请求失败' for j in groups if j['failed']]
        return dict(batches=s.get('batches',[])+groups,round=int(more),warnings=warnings,log=log)

    def check(s):
        refs=combine(s['batches'])
        valid=[r for r in refs if r['body'].strip()]
        tokens=s['tokens']
        limits='预置论文笔记，仅用于流程演示。' if s['source']=='demo' else '仅使用搜索摘要和论文元数据，未核验全文。'
        if s['ai'] and valid:
            # Bound model input, favor sources that cover several directions.
            candidates=sorted(valid,key=lambda r:len(r['terms']),reverse=True)[:24]
            ids,notes,used=agents.review(s['topic'],candidates)
            valid=[r for r in candidates if r['id'] in ids]
            limits+=' '+notes
            tokens+=used
        elif s['source']!='demo':
            valid=[r for r in valid if any(relevant(t,r) for t in r['terms'])]
            limits+=' 使用关键词覆盖率初筛，不能替代人工核实。'
        for r in refs:
            r['selected']=r in valid
        gaps,extra,cost=reflect(s,refs)
        if s['source']=='demo':
            gaps=[]
        if gaps and not extra:
            limits+=' 证据不足的方向：'+'、'.join(gaps)+'。'
        msg=f'{len(refs)} 个独立来源，{len(valid)} 条可用。'
        if extra:
            msg+=f'{len(extra)} 个方向少于两条证据，安排一轮补搜。'
        elif gaps:
            msg+='已达补搜上限，保留证据不足提示。'
        else:
            msg+='无需补搜。'
        return dict(refs=refs,gaps=gaps,supplement=extra,tokens=tokens+cost,
                    limits=limits,log=note(s,'反思',msg))

    def write(s):
        valid=[r for r in s['refs'] if r['selected']]
        mode='资料整理'
        tokens=s['tokens']
        if not valid:
            answer='没有足够的可用摘要，暂不生成结论。请调整主题或检索方向。'
        elif s['ai']:
            answer,used=agents.write(s['topic'],valid,s['limits'])
            tokens+=used
            mode='DeepSeek 综合'
        elif s['source']=='demo':
            mode='离线示例'
            answer='DPR 把问题和段落分别编码，在索引里查找相关文本 [1]。RAG 将候选文本作为生成答案的依据 [2]。\n\n评测建议\n使用同一批问题对比稠密检索与 BM25，观察目标领域的召回表现 [3]。'
        else:
            answer='以下为来源摘录，未进行模型综合。\n\n'+'\n\n'.join(
                f"[{r['id']}] {r['title']}\n{r['body'][:320]}"+('…' if len(r['body'])>320 else '') for r in valid)
        return dict(answer=answer,tokens=tokens,mode=mode,log=note(s,'完成',mode))

    g=StateGraph(Research)
    g.add_node('plan',plan)
    g.add_node('collect',lambda s:retrieve(s,False))
    g.add_node('check',check)
    g.add_node('extend',lambda s:retrieve(s,True))
    g.add_node('write',write)
    g.add_edge(START,'plan')
    g.add_edge('plan','collect')
    g.add_edge('collect','check')
    g.add_conditional_edges('check',lambda s:'extend' if s['supplement'] else 'write')
    g.add_edge('extend','check')
    g.add_edge('write',END)
    return g.compile(checkpointer=saver,interrupt_after=list(STAGES))


def dispatch(jobs,record):
    return asyncio.run(bridge.batch(jobs,record))


def current(graph,config):
    snap=graph.get_state(config)
    if not snap.values:
        raise ValueError('找不到对应任务。')
    result={k:v for k,v in snap.values.items() if k!='batches'}
    result.update(id=config['configurable']['thread_id'],next=snap.next[0] if snap.next else '',
                  revision=snap.config['configurable']['checkpoint_id'])
    return result


def command(data,emit=lambda *a:None):
    op=data.get('op')
    with closing(sqlite3.connect(DB,timeout=20,check_same_thread=False)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,topic TEXT,stamp TEXT,stage TEXT)')
        if op=='list':
            return dict(ai=bool(os.getenv('DEEPSEEK_API_KEY')),topic=TOPIC,stages=STAGES,
                        jobs=[dict(id=i,topic=q,stamp=t,stage=s) for i,q,t,s in
                              db.execute('SELECT * FROM jobs ORDER BY stamp DESC,rowid DESC')])
        job=uuid.uuid4().hex if op=='start' else str(data.get('id',''))
        config={'configurable':{'thread_id':job}}
        graph=build(SqliteSaver(db),emit)
        if op=='open':
            return current(graph,config)
        if not LOCK.acquire(blocking=False):
            raise ValueError('已有阶段在执行，请稍后继续。')
        try:
            if op=='start':
                topic=str(data.get('q','')).strip()
                src=data.get('source')
                if src not in SOURCES or not 1<=len(topic)<=180 or (src=='demo' and topic!=TOPIC):
                    raise ValueError('请检查研究主题和来源模式。')
                ai=data.get('ai') is True
                if ai and not os.getenv('DEEPSEEK_API_KEY'):
                    raise ValueError('未配置 DeepSeek，请关闭模型选项。')
                raw=str(data.get('terms','')).strip()
                terms=agents.clean_terms(raw) if raw and src!='demo' else []
                seed=dict(topic=topic,terms=terms,source=src,ai=ai,round=0)
            elif op=='next':
                state=current(graph,config)
                if not state['next'] or state['revision']!=data.get('revision'):
                    raise ValueError('检查点已变化，请重新打开本机任务。')
                if state['ai'] and not os.getenv('DEEPSEEK_API_KEY'):
                    raise ValueError('恢复此任务需要配置 DeepSeek。')
                if state['next']=='collect' and state['source']!='demo' and 'terms' in data:
                    terms=agents.clean_terms(data['terms'])
                    if terms!=state['terms']:
                        log=state['log']+[dict(stage='人工调整',message=' · '.join(terms))]
                        graph.update_state(config,{'terms':terms,'log':log},as_node='plan')
                seed=None
            else:
                raise ValueError('不支持的操作。')
            graph.invoke(seed,config,durability='sync')
            result=current(graph,config)
            db.execute("""INSERT INTO jobs VALUES(?,?,datetime('now','localtime'),?)
                        ON CONFLICT(id) DO UPDATE SET stamp=excluded.stamp,stage=excluded.stage""",
                       (job,result['topic'],result['next']))
            db.commit()
            return result
        finally:
            LOCK.release()

