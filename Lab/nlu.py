"""Natural-language fallback for the device command pipeline.

The deterministic parser stays authoritative.  This module only asks a small
Qwen model to rewrite an unmatched spoken sentence into one short canonical
command; the caller re-runs the local parser, entity resolution and all device
safety gates on that rewritten command before anything is sent.
"""
import json,re,time
import qwen_api
from signals import word

NEG=r'吗|呢|没有|是不是|如果|假如|算了|还是|[?？]|然后|同时|接着|先别|不要|别切|别改|取消|等等|等一下'
_cache={}

def _cache_key(text,context):
    sig=','.join(sorted(str(x.get('id','')) for x in (context or {}).get('signalList',[])))
    return (text,sig,(context or {}).get('pgm'),(context or {}).get('pvw'))

def clear_cache():_cache.clear()

def compact_context(context):
    context=context or {}
    catalog=context.get('catalog') or {}
    rows=catalog.get('signals') or context.get('signalList') or []
    signals=[]
    for row in rows[:120]:
        words=row.get('words') or []
        signals.append(dict(id=row.get('id'),名称=list(dict.fromkeys([x for x in (row.get('labels') or [])+words if x]))[:12]))
    return dict(当前主输出=context.get('pgm'),当前预监=context.get('pvw'),
                信号=signals,ME登记=context.get('windows') or {},
                模板={k:dict(层=v.get('layers'),输入=v.get('inputs')) for k,v in (context.get('templates') or {}).items()},
                节目=(context.get('program') or {}).get('title',''))

SYSTEM=('你是直播导播口令理解器，把一句口语改写成一条最短的标准口令。只输出 JSON，格式 {"cmd":"...","confidence":0到1}。'
        '规则：1) 目标信号只能使用上下文「信号」里出现过的名称或 id，禁止编造；2) 准备/备/预监/看一下 → "X准备"；'
        '硬切/切/切到/直接切/切出去/上主输出 → "切X"；窗口或ME模板名可直接作为信号，如 "ME1准备"；'
        '3) 一次只输出一条口令，多个动作用分号也视为无效；4) 疑问、否定、条件、转述、闲聊、含糊、目标不在列表或拿不准 → '
        '{"cmd":"","confidence":0}；5) 不得添加原话没有的动作、数字或方向。')

def _parse(reply):
    if not isinstance(reply,str):return '',''
    m=re.search(r'\{.*\}',reply,re.S)
    if not m:
        return '','' if not reply.strip() else (reply.strip(),'')
    try:j=json.loads(m[0])
    except Exception:return '',''
    if not isinstance(j,dict):return '',''
    return str(j.get('cmd','') or '').strip(),str(j.get('confidence','') or '')

def clean_cmd(cmd):
    if not isinstance(cmd,str):return ''
    cmd=cmd.strip().strip('`"\'“”‘’ ')
    cmd=re.sub(r'^(?:标准口令|口令|cmd)\s*[:：]\s*','',cmd)
    if not 2<=len(cmd)<=40 or re.search(r'[\n\r]|然后|同时|接着|，|,|。|吗|呢|别|不要|取消|如果|假如|还是|算了|[?？；;]',cmd):return ''
    return cmd

def interpret(text,context,key,region,timeout=1.8):
    if not key:return ''
    body=dict(model='qwen-flash',enable_thinking=False,temperature=0,max_tokens=90,
              messages=[dict(role='system',content=SYSTEM),
                        dict(role='user',content=json.dumps(dict(原话=text,上下文=compact_context(context)),ensure_ascii=False))])
    reply=qwen_api.completion(body,key,region,timeout)
    cmd,_=_parse(reply)
    return clean_cmd(cmd)

def suggest_correction(text,context,key,region,budget=2000,miss=True):
    """Return one locally-validated-looking canonical command, or ''. Never raises."""
    if not miss or not key:return ''
    if not isinstance(text,str) or not 3<=len(text)<=70:return ''
    if re.search(NEG,text):return ''
    k=_cache_key(text,context)
    hit=_cache.get(k)
    if hit and time.monotonic()-hit[0]<120:return hit[1]
    timeout=max(.8,min(2.2,(budget or 2000)/1000-.35))
    try:cmd=clean_cmd(interpret(text,context,key,region,timeout))
    except Exception:cmd=''
    if cmd and cmd!=text:
        _cache[k]=(time.monotonic(),cmd)
        if len(_cache)>64:
            for old in sorted(_cache,key=lambda x:_cache[x][0])[:16]:_cache.pop(old,None)
        return cmd
    return ''
