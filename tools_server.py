"""DeepScout tools, exposed only via the local MCP stdio transport."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'.v3lib'))
import asyncio
import html
import os
import json
import re
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from mcp.server.fastmcp import FastMCP
from app import SAMPLE
from agents import SAMPLE_TERMS

server=FastMCP('DeepScout')


def clean_url(value):
    try:
        p=urlsplit(value)
        if p.scheme not in ('http','https') or not p.hostname or p.username or p.password:
            return ''
        return urlunsplit((p.scheme,p.netloc.lower(),p.path,p.query,''))
    except ValueError:
        return ''


def encyclopedia(term):
    lang='zh' if re.search('[一-鿿]',term) else 'en'
    params=urlencode(dict(action='query',list='search',srsearch=term,srlimit=4,format='json'))
    req=Request(f'https://{lang}.wikipedia.org/w/api.php?'+params,
                headers={'User-Agent':'DeepScout/3.0 (https://github.com/mkbk3001-eng)'})
    with urlopen(req,timeout=10) as r:
        items=json.load(r)['query']['search']
    return [dict(title=x['title'],body=html.unescape(re.sub('<[^>]*>','',x['snippet']))[:800],
                 url=f"https://{lang}.wikipedia.org/?curid={x['pageid']}",kind='百科摘要') for x in items]


def web(term):
    from ddgs import DDGS
    key=os.getenv('BRAVE_SEARCH_API_KEY')
    if key:
        req=Request('https://api.search.brave.com/res/v1/web/search?'+urlencode(dict(q=term,count=5)),
                    headers={'Accept':'application/json','X-Subscription-Token':key})
        with urlopen(req,timeout=15) as res:
            data=json.load(res)
        items=[dict(title=x['title'][:240],body=html.unescape(re.sub('<[^>]*>','',x.get('description','')))[:900],
                    url=clean_url(x['url']),kind='网页摘要') for x in data.get('web',{}).get('results',[]) if clean_url(x['url'])]
        return dict(provider='Brave API',items=items)
    try:
        results=DDGS(timeout=9).text(term,max_results=5,backend='yahoo',safesearch='moderate')
        hits=[]
        for x in results:
            href=x.get('href','')
            url=clean_url(href)
            if url:
                hits.append(dict(title=x['title'][:240],body=(x.get('body') or '')[:900],
                                 url=url,kind='网页摘要'))
        if hits:
            return dict(provider='Yahoo',items=hits)
    except Exception:
        pass
    return dict(provider='Wikipedia（网页搜索未返回结果，已回退）',items=encyclopedia(term))


def collect(tool,query):
    term=query.strip()
    if not 1<=len(term)<=180:
        raise ValueError('无效的检索词')
    if tool=='sample':
        i=SAMPLE_TERMS.index(term)
        t,b,u=SAMPLE[i]
        return dict(provider='离线资料',items=[dict(title=t,body=b,url=u,kind='示例笔记')])
    if tool=='papers':
        from workflow import search
        return dict(provider='Crossref',items=[dict(**x,kind='论文摘要') for x in search(term)])
    return web(term)


@server.tool()
async def search_web(query:str)->dict:
    """Search public web snippets, falling back to Wikipedia when unavailable."""
    return await asyncio.to_thread(collect,'web',query)


@server.tool()
async def search_papers(query:str)->dict:
    """Search Crossref for papers and DOI records."""
    return await asyncio.to_thread(collect,'papers',query)


@server.tool()
async def sample_notes(query:str)->dict:
    """Look up a bundled note without network access."""
    return await asyncio.to_thread(collect,'sample',query)


if __name__=='__main__':
    server.run(transport='stdio')
