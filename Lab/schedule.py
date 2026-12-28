"""Delayed follow-up cues: “cut to X, N seconds later run these steps”.

Only parses the time-triggered structure.  Every follow-up step is still
validated and executed through the normal deterministic command pipeline
(server._plan_once via tc_action), never directly here.
"""
import re, threading, time, unicodedata

STATE='armed'   # armed -> waiting -> running -> done / failed / cancelled
_jobs=[]
_seq=0
_lock=threading.Lock()
_last_pgm=None

CN={'零':0,'一':1,'二':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}

def _seconds(token):
    token=token.strip()
    if '半' in token:
        token=token.replace('半','')
        base=_seconds(token) if token else 0
        return base+0.5
    if re.fullmatch(r'\d+(?:\.\d+)?',token):return float(token)
    if token in CN:return float(CN[token])
    m=re.fullmatch(r'([一二两三四五六七八九])?十([一二三四五六七八九])?',token)
    if m:
        a=CN[m[1]] if m[1] else 1
        b=CN[m[2]] if m[2] else 0
        return float(a*10+b)
    return None

STEP_SPLIT=re.compile(r'(?:[，,；;]\s*)?(?:然后|接着|随后|之后再|再)(?=\s*(?:把|将|作为|放在|放到|摆到|移到|置于|切|让|给|上|送|推|放|换|ME|me|输入|播放|全屏|收|关闭|关掉|撤|打开))|[，,]\s*(?=(?:放在|放到|摆到|移到|置于|作为|包装|关闭|关掉|撤|切|ME|me|输入|再|然后))')

def parse(text):
    s=unicodedata.normalize('NFKC',text).strip()
    if not re.search(r'秒',s):return None
    m=re.search(r'(?:等到?|当|如果)?(?:我)?(?:一会儿|待会儿|待会|等会儿|等会)?(?:会|要)?(?:再)?(?:切到|切出|切至|切|换到|换)\s*(?P<t>[^，,。；;]{1,24}?)\s*(?:之后|以后|过后|后)\s*[，,、]?\s*(?:过|等|等待)?\s*(?P<d>[0-9零一二两三四五六七八九十半.]+)\s*秒(?:钟)?(?:\s*(?:之后|以后|后))?[，,、:]?\s*(?P<rest>.+)$',s)
    if not m:return None
    trigger=m['t'].strip()
    if trigger.startswith('把'):trigger=trigger[1:]
    if len(trigger)<2 or trigger in ('之','后','过','出','以后','之后'):return None
    delay=_seconds(m['d'])
    if delay is None or not 0<=delay<=300:return None
    rest=m['rest'].strip().rstrip('。.!！')
    if not rest:return None
    steps=[x.strip(' ，,。') for x in STEP_SPLIT.split(rest) if x.strip(' ，,。')]
    if not steps:return None
    return dict(trigger=trigger,delay=delay,steps=steps,raw=text)

def add(trigger,target,delay,steps,trigger_name='',exec_steps=None):
    global _seq
    with _lock:
        _seq+=1
        job=dict(id=_seq,trigger=trigger,target=target,triggerName=trigger_name or trigger,delay=delay,
                 steps=list(steps),exec_steps=list(exec_steps) if exec_steps else None,
                 state=STATE,created=time.time(),due=None,results=[],error='')
        _jobs.append(job)
        del _jobs[:-12]
        return dict(job)

def view():
    with _lock:
        return [dict(id=j['id'],trigger=j['target'],triggerName=j['triggerName'],delay=j['delay'],
                     steps=j['steps'],state=j['state'],
                     results=[dict(step=r['step'],ok=r['ok'],message=r['message']) for r in j['results']],
                     error=j['error']) for j in _jobs[-8:]]

def clear():
    with _lock:
        n=sum(1 for j in _jobs if j['state'] in ('armed','waiting'))
        for j in _jobs:
            if j['state'] in ('armed','waiting'):j['state']='cancelled'
        return n

def tick(pgm,now,runner):
    """Called from the server tick loop with current PGM source id."""
    global _last_pgm
    prev=_last_pgm;_last_pgm=pgm
    ready=[]
    with _lock:
        for j in _jobs:
            if j['state']=='armed' and prev is not None and prev!=j['target'] and pgm==j['target']:
                j['state']='waiting';j['due']=now+j['delay']
            elif j['state']=='waiting' and now>=j['due']:
                j['state']='running';ready.append(dict(j))
    for j in ready:
        threading.Thread(target=_run,args=(j,runner),daemon=True).start()

def _run(job,runner):
    results=[]
    ok=True
    for step in (job.get('exec_steps') or job['steps']):
        try:
            msg=runner(step) or ''
            results.append(dict(step=step,ok=True,message=str(msg)[:160]))
        except Exception as e:
            ok=False
            results.append(dict(step=step,ok=False,message=str(e)[:160]))
            break
    with _lock:
        for j in _jobs:
            if j['id']==job['id']:
                j['results']=results
                j['state']='done' if ok else 'failed'
                if not ok:j['error']=results[-1]['message']
                break
