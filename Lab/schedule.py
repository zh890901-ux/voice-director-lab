"""Delayed follow-up cues.

Two shapes:
- signal-triggered: “切到 X 之后 N 秒，依次执行步骤” (waits for PGM to become X)
- plain timer:      “N 秒之后，依次执行步骤”

Only parses timing/steps.  Every step is still executed through the normal
deterministic command pipeline (server._plan_once via tc_action), never
directly here.
"""
import re, threading, time, unicodedata

STATE='armed'   # armed -> waiting -> running -> done / failed / cancelled
_jobs=[]
_seq=0
_lock=threading.Lock()
_last_pgm=None

CN={'零':0,'一':1,'二':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}
STOP={'出','到','至','了','完','好','一下','过去','切','换'}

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

def _normalize(text):
    s=unicodedata.normalize('NFKC',str(text)).strip()
    s=re.sub(r'[呃嗯额]','',s)
    return s

def _split(rest):
    rest=rest.strip().rstrip('。.!！')
    out=[]
    for x in STEP_SPLIT.split(rest):
        x=x.strip(' ，,。')
        if not x:continue
        x=re.sub(r'^(?:然后再|然后|接着|随后|再|并且|并|同时)[，,\s]*','',x).strip(' ，,。')
        if x:out.append(x)
    return out

def parse(text):
    """Detect ‘cut to X, then after N seconds ...’ (explicit or anaphoric)."""
    s=_normalize(text)
    if '秒' not in s:return None
    anchors=[]
    # explicit: 切出/切到 X 之后/后；或「切到 X，然后 3 秒后...」
    for m in re.finditer(r'(?:切到|切出|切至|切|换到|换)\s*([^，,。；;]{1,24}?)\s*(?:之后|以后|过后|后)',s):
        t=m.group(1).strip()
        if t and t not in STOP and len(t)>=2:anchors.append((m,t))
    if not anchors:
        for m in re.finditer(r'(?:切到|切出|切至|切|换到|换)\s*([^，,。；;]{1,24}?)\s*[,，]\s*(?=(?:然后|接着|随后|再)?\s*(?:过|等|等待|再)?\s*[0-9零一二两三四五六七八九十半.]+\s*秒)',s):
            t=m.group(1).strip()
            if t and t not in STOP and len(t)>=2:anchors.append((m,t))
    # anaphoric: 切出之后 (trigger mentioned earlier in the same sentence)
    if not anchors:
        for m in re.finditer(r'(?:切出|切了|切过|切到|切|换)\s*(?:之后|以后|过后|后)',s):
            pre=s[:m.start()]
            prev=[x for x in re.finditer(r'(?:切到|切出|切至|切|换到|换)\s*([^，,。；;]{1,24})',pre)
                  if x.group(1).strip() not in STOP and len(x.group(1).strip())>=2]
            if prev:
                anchors.append((m,prev[-1].group(1).strip()))
    if not anchors:return None
    m,trigger=anchors[-1]
    after=s[m.end():]
    dm=re.match(r'^[\s，,、:：]*(?:然后|接着|随后)?\s*(?:过|等|等待|再)?\s*([0-9零一二两三四五六七八九十半.]+)\s*秒(?:钟)?(?:之后|以后|后)?[\s，,、:：]*(.+)$',after)
    if not dm:return None
    delay=_seconds(dm.group(1))
    if delay is None or not 0<=delay<=300:return None
    steps=_split(dm.group(2))
    if not steps:return None
    return dict(trigger=trigger,delay=delay,steps=steps,raw=text)

def parse_timer(text):
    """Plain timer: ‘三秒之后把DSK1下掉’ / ‘过三秒，把DSK1下掉’ (no signal trigger)."""
    s=_normalize(text)
    if '秒' not in s:return None
    m=re.fullmatch(r'(?:过|等|等待|再)\s*([0-9零一二两三四五六七八九十半.]+)\s*秒(?:钟)?(?:之后|以后|后)?\s*[，,、]?\s*(.+)',s)
    if not m:
        m=re.fullmatch(r'([0-9零一二两三四五六七八九十半.]+)\s*秒(?:钟)?(?:之后|以后|后)\s*[，,、]?\s*(.+)',s)
    if not m:return None
    delay=_seconds(m.group(1))
    if delay is None or not 0<=delay<=300:return None
    steps=_split(m.group(2))
    if not steps:return None
    return dict(delay=delay,steps=steps,raw=text)

def add(trigger,target,delay,steps,trigger_name='',exec_steps=None,timer=False):
    global _seq
    with _lock:
        _seq+=1
        job=dict(id=_seq,kind='timer' if timer else 'cut',
                 trigger=(trigger or ''),target=(target or ''),triggerName=trigger_name or trigger or '延时',delay=delay,
                 steps=list(steps),exec_steps=list(exec_steps) if exec_steps else None,
                 state=('waiting' if timer else STATE),created=time.time(),
                 due=(time.monotonic()+delay if timer else None),results=[],error='')
        _jobs.append(job)
        del _jobs[:-12]
        return dict(job)

def view():
    with _lock:
        return [dict(id=j['id'],kind=j['kind'],trigger=j['target'],triggerName=j['triggerName'],delay=j['delay'],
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
            if j['state']=='armed' and j['kind']=='cut' and prev is not None and prev!=j['target'] and pgm==j['target']:
                j['state']='waiting';j['due']=now+j['delay']
            elif j['state']=='waiting' and j['due'] is not None and now>=j['due']:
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
