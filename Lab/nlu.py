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
                最近口令=context.get('recent') or [],
                节目=(context.get('program') or {}).get('title',''))

SYSTEM=('你是直播导播口令理解器，把一句口语改写成一条最短的标准口令。只输出 JSON，格式 {"cmd":"...","confidence":0到1}。'
        '规则：1) 目标信号只能使用上下文「信号」里出现过的名称或 id，禁止编造；2) 准备/备/预监/看一下 → "X准备"；'
        '硬切/切/切到/直接切/切出去/上主输出 → "切X"；窗口或ME模板名可直接作为信号，如 "ME1准备"；'
        '3) 一次只输出一条口令，多个动作用分号也视为无效；4) 疑问、否定、条件、转述、闲聊、含糊、目标不在列表或拿不准 → '
        '{"cmd":"","confidence":0}；5) 不得添加原话没有的动作、数字或方向。'
        '6) 窗数不是 ME 编号：「双视窗/两窗」=2 窗，「三视窗/三窗/三分屏」=3 窗（对应 3 层模板，例如 ME2），'
        '绝不能把「三视窗」写成 ME3，「四窗」写成 ME4；原话没明确说 ME 几时，cmd 里不要写 ME 编号（直接写「双窗…」「三视窗准备」即可）。'
        '7) 原话可能含语音识别错字或同音词（如「双十创」≈「双视窗」、「背」≈「准备」），'
        '请结合信号表、模板层数、当前 PGM/PVW 和最近口令推断；只在很有把握时输出，否则输出空。')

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

def _window_count(text):
    t=re.sub(r'\s+','',text)
    m=re.search(r'([二两2三3四4])\s*(?:视窗|窗|框|分屏)',t)
    if not m:return None
    return {'二':2,'两':2,'2':2,'三':3,'3':3,'四':4,'4':4}[m[1]]

def _consistent(text,cmd,context):
    """LLM 改写不得把「N 视窗」误映射到层数不符的 ME，也不得偷换显式 ME 编号。"""
    try:
        count=_window_count(text)
        explicit=re.search(r'me\s*([1-8])',word(text))
        tpl=(context or {}).get('templates') or {}
        m=re.search(r'me\s*([1-8])',word(cmd))
        if explicit and m and m[1]!=explicit[1]:return False
        if count:
            if m and not explicit:
                info=tpl.get('ME'+m[1]) or tpl.get('me'+m[1]) or {}
                layers=info.get('层') or info.get('layers')
                # 没有模板信息时不能证明层数一致，同样拒绝（宁可不执行）
                if not layers or int(layers)!=count:return False
            if '双窗' in cmd and count!=2:return False
            if count==3 and ('me3' in word(cmd).replace('me3窗','')):return False
        return True
    except Exception:
        return True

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
    if cmd and not _consistent(text,cmd,context):cmd=''
    if cmd and cmd!=text:
        _cache[k]=(time.monotonic(),cmd)
        if len(_cache)>64:
            for old in sorted(_cache,key=lambda x:_cache[x][0])[:16]:_cache.pop(old,None)
        return cmd
    return ''
