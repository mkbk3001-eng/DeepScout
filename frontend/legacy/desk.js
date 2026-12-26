const $=id=>document.getElementById(id)
const set=(id,text)=>$(id).textContent=text
function el(parent,tag,text,cls=''){
 const x=document.createElement(tag);x.textContent=text;x.className=cls;parent.append(x);return x
}
let current=null,running=false,stop=false,config
const stage=id=>config.stages[id]||'已完成'
const request=(path,data)=>fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
async function jobs(data){
 const r=await request('/jobs',data),result=await r.json()
 if(!r.ok)throw Error(result.error)
 return result
}
async function refresh(){
 config=await jobs({op:'list'})
 $('history').replaceChildren(new Option('本机任务 · '+config.jobs.length,''))
 for(const job of config.jobs)$('history').add(new Option(job.stamp+' · '+stage(job.stage)+' · '+job.topic,job.id))
 $('history').value=current?.id||''
}
function controls(){
 const demo=$('source').value==='demo',locked=!!current
 $('fresh').disabled=$('history').disabled=running
 $('source').disabled=running||locked
 $('ai').disabled=!config.ai||locked||running
 $('q').readOnly=demo||locked||running
 $('terms').readOnly=demo||running||(locked&&current.next!=='collect')
 $('plan').hidden=locked||running
 $('go').hidden=running||!!(locked&&!current.next)
 $('pause').hidden=!running;$('pause').disabled=stop
 set('go',locked?'继续 · '+stage(current.next)+' →':'开始调研 →')
 $('save').disabled=!current?.answer||running
 set('key',(demo?'使用预置笔记。':'检索词将发送到所选外部来源。')+(config.ai?' 勾选后发送主题和资料，可能计费。':' 未配置模型，使用规则和原文摘录。'))
 set('pause',stop?'等待本阶段完成…':'阶段结束后暂停')
}
function log(e){
 el($('runlog'),'li',e.stage+' · '+e.message)
 $('runlog').scrollTop=$('runlog').scrollHeight
}
function tab(refs){
 $('refs').hidden=!refs;$('report').hidden=refs
 $('sources').classList.toggle('active',refs);$('view').classList.toggle('active',!refs)
}
function render(){
 const s=current||{},refs=s.refs||[]
 for(const id of ['stats','refs','progress','runlog'])$(id).replaceChildren()
 if(current){
  $('source').value=s.source;$('ai').checked=s.ai;$('q').value=s.topic;$('terms').value=s.terms.join('\n')
 }
 set('mode',s.mode||(s.next?(running?'正在执行':'已保存 · '+stage(s.next)):'DEEPSCOUT / 03'))
 set('title',s.topic||'准备调研')
 set('warn',(s.warnings||[]).join('\n'))
 for(const [n,label] of [[s.terms?.length||0,'方向'],[refs.length,'来源'],[refs.filter(x=>x.selected).length,'可用'],[s.round||0,'轮补搜'],[s.tokens||0,'Tokens']]){
  const span=el($('stats'),'span',label);const b=document.createElement('b');b.textContent=n;span.prepend(b)
 }
 const stages=['plan','collect','check','extend','write']
 for(const [i,id] of stages.entries()){
  const skip=id==='extend'&&!s.round&&(!s.next||s.next==='write')&&current
  const done=current&&(!s.next||i<stages.indexOf(s.next))
  el($('progress'),'span',skip?'无需补搜':stage(id),skip?'':s.next===id?'next':done?'done':'')
 }
 for(const e of s.log||[])log(e)
 const agenda=(s.terms||[]).map((t,i)=>(i+1)+'. '+t).join('\n')
 set('body',s.answer||(s.next?'检索计划\n'+agenda+(s.next==='extend'?'\n\n补搜方向\n'+s.supplement.map(x=>x.query).join('\n'):''):'选择资料来源，点击「仅规划」预览方向，或直接开始调研。'))
 set('note',s.limits||'每阶段结束后自动保存。补搜最多一轮，来源不足的方向会保留提示。')
 set('sources','参考来源 ('+refs.length+')')
 refs.forEach(r=>{
  const d=el($('refs'),'details','')
  el(d,'summary','['+r.id+'] '+r.title)
  el(d,'small',[r.provider,r.kind,r.year,r.selected?'已采用':'未采用',...r.terms].filter(Boolean).join(' · '))
  el(d,'p',r.body||'只有标题，未纳入写作。')
  const link=el(d,'a','查阅来源 ↗');link.href=r.url;link.target='_blank';link.rel='noopener noreferrer'
  d.open=r.id===1
 })
 controls()
}
function fresh(){
 current=null;stop=false;$('history').value='';$('ai').checked=false
 $('q').value=$('source').value==='demo'?config.topic:''
 $('terms').value='';set('status','');set('timer','就绪');tab(false);render()
}
async function step(data){
 const res=await request('/step',data)
 if(!res.ok)throw Error('请求失败')
 const reader=res.body.pipeThrough(new TextDecoderStream()).getReader()
 let buffer='',out
 for(;;){
  const part=await reader.read()
  if(part.done)break
  buffer+=part.value
  const frames=buffer.split('\n\n');buffer=frames.pop()
  for(const frame of frames){
   const e=JSON.parse(frame.slice(6))
   if(e.stage==='错误')throw Error(e.message)
   if(e.result)out=e.result;else log(e)
  }
 }
 if(!out)throw Error('响应中断，可从本机任务重新打开最近保存的进度。')
 return out
}
async function run(planOnly){
 if(running)return
 if(!$('q').value.trim()){set('status','请填写主题');return}
 stop=false;running=true;controls();tab(false);set('status','')
 const start=performance.now()
 const clock=setInterval(()=>set('timer',((performance.now()-start)/1000).toFixed(1)+' s'),150)
 try{
  do{
   const data=current?{op:'next',id:current.id,revision:current.revision,terms:$('terms').value}:
    {op:'start',q:$('q').value,source:$('source').value,ai:$('ai').checked,terms:$('terms').value}
   set('mode','执行中 · '+stage(current?.next||'plan'))
   current=await step(data);render()
   if(planOnly||!current.next||stop)break
  }while(current.next)
  if(current.next)set('status',current.next==='collect'&&current.source!=='demo'?'计划已保存。可修改方向再继续。':'已保存，随时可以继续。')
 }catch(e){set('status',e.message)}
 finally{
  clearInterval(clock);running=false;stop=false
 if(current)render()
  else {controls();set('mode','未完成')}
  await refresh()
 }
}
$('pause').onclick=()=>{stop=true;controls()}
$('go').onclick=()=>run(false);$('plan').onclick=()=>run(true)
$('fresh').onclick=fresh;$('source').onchange=()=>{const prev=$('q').value;fresh();if(prev!==config.topic&&$('source').value!=='demo')$('q').value=prev}
$('history').onchange=async()=>{
 if(!$('history').value)return fresh()
 try{current=await jobs({op:'open',id:$('history').value});render();tab(false);set('status','');set('timer','已恢复')}
 catch(e){set('status',e.message)}
}
$('sources').onclick=()=>tab(true);$('view').onclick=()=>tab(false)
$('save').onclick=()=>{
 const s=current
 const content=['# '+s.topic,s.mode,'## 研究方向',...s.terms,'## 调研报告',s.answer,'## 证据与局限',s.limits,...s.warnings,'## 参考来源',...s.refs.map(r=>'['+r.id+'] '+r.title+' · '+r.provider+(r.selected?' · 已采用':' · 未采用')+'\n\n'+r.url+'\n\n'+r.body)].join('\n\n')
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([content],{type:'text/markdown;charset=utf-8'}));a.download='DeepScout-'+s.id.slice(0,8)+'.md';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
refresh().then(fresh).catch(e=>set('status',e.message))

