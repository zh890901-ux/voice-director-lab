"""Shared vocabulary. Simulation roles do not imply physical channel numbers."""
import re, unicodedata
from collections import defaultdict

NAMES={'H':'主持人','B':'二机','S':'上海记者','K':'香港记者','E':'专家','D':'行情','G':'企业嘉宾','T':'交易员','F':'发布厅','P':'电话研究员','I':'同传','V1':'消费观察','V2':'快讯','V3':'片花','V4':'企业调查','V5':'发布会回放','V6':'居民调查','V7':'要闻回顾','V8':'片尾','V0':'片头'}
PEOPLE=dict(H='林岚',B='林岚',S='周遥',K='何宁',E='陈川',G='叶青',T='秦越',P='苏文')
for n in range(1,9):NAMES['M'+str(n)]='M/E '+str(n)
TITLES={'T1':'消费新变化','T2':'消费观察','T3':'快讯','T4':'市场追踪'}
MAP={v:k for k,v in NAMES.items()}
for k,s in dict(H='一机 1机 1号机 主持 主播 林岚 摄像机1',B='2号机 2机 摄像机2',S='上海 上海连线 3号机 3机 周遥 沪上记者',K='香港 香港连线 4号机 4机 何宁',E='嘉宾 专家老师 远端专家 zoom专家 陈川 5机 5号机',D='大盘 行情图 数据大屏 6机 6号机 行情大屏',F='现场 发布会 会场',G='企业代表 叶青',T='交易员 秦越',P='电话嘉宾 苏文',I='译员 翻译',V1='消费观察小片 1号片 第1条片子',V2='快讯小片 2号片').items():
    MAP.update({x:k for x in s.split()})
for n in range(9):
    for x in ('小片'+str(n),str(n)+'号小片','第'+str(n)+'条小片','片'+str(n)):MAP[x]='V'+str(n)
    if n:MAP['me'+str(n)]='M'+str(n)

CN='零一二三四五六七八九'
NUM={ch:str(n) for n,ch in enumerate(CN)}
NUM.update({'十'+(CN[n] if n else ''):str(10+n) for n in range(10)})
NUM.update({str(n):str(n) for n in range(1,17)})

NUM.update({CN[a]+'十'+(CN[b] if b else ''):str(a*10+b) for a in range(2,10) for b in range(10)})
def digits(s):
    return re.sub('[二三四五六七八九]?十[一二三四五六七八九]?|[零一二三四五六七八九]',lambda m:NUM[m[0]],s)

def word(s):
    s=digits(re.sub(r'[，,。!！、\s]','',unicodedata.normalize('NFKC',s).lower()).replace('m/e','me').replace('艾美','me').replace('米易','me'))
    s=re.sub(r'(?<![a-z])m\s*([1-8])',r'me\1',s)
    s=re.sub(r'^合成([1-8])',r'me\1',s)
    return s

def camera(s):
    m=re.fullmatch(r'(?:(?:cam(?:era)?|摄像机)[-_]?0?(\d+)|(\d+)号?机)',word(s))
    if m and 1<=int(m[1] or m[2])<=44:return m[1] or m[2]

def camera_words(n):
    return [x%n for x in ('cam%s','camera%s','摄像机%s','%s号机','%s机')]

def channel_words(k):
    if k.startswith('ddr'):
        return [x%k[3:] for x in ('ddr%s','播放器%s','%s号播放器','播放器%s号','%s号播放机','播放机%s')]
    if k.startswith('input'):return [k,'输入'+k[5:]]
    return [k,'me'+k[1:],'合成'+k[1:]] if k.startswith('v') else [k]

for i in range(1,45):
    k=MAP.get(str(i)+'号机','IN'+str(i))
    NAMES.setdefault(k,'输入'+str(i))
    for x in camera_words(i)+channel_words('input'+str(i)):MAP[x]=k
for i in range(1,5):
    k='DDR'+str(i)
    NAMES[k]='DDR '+str(i)
    for x in channel_words(k.lower()):MAP[x]=k
for i in range(1,9):
    MAP['合成'+str(i)]='M'+str(i)

def sim_aliases(program):
    from channel_plan import labels_for
    out={**MAP,**program['aliases']}
    for k,row in program.get('allocation',{}).items():
        target=MAP.get(k) or out.get('me'+k[1:] if k.startswith('v') else '')
        if target:
            for label in labels_for(row):
                x=word(label)
                if x not in out:out[x]=target
                elif out[x]!=target:out[x]=None
    return {x:k for x,k in out.items() if k}

def index(table):
    result=defaultdict(set)
    for k,fields in table.items():
        for label in fields.values():
            n=camera(label)
            if n:result[n].add(k)
    return {n:sorted(ids) for n,ids in result.items()}

def safe_label(s):
    return bool(re.fullmatch(r'[a-z0-9一-龥_-]{1,36}',s)) and not re.search(
        '切|别|不要|取消|如果|还是|然后|准备|预监|上屏|播出|吗|先等|停止|延时|秒|左右|再上|推子|静音|分贝',s)

def _edit1(a,b):
    if a==b:return True
    la,lb=len(a),len(b)
    if abs(la-lb)>1:return False
    if la==lb:return sum(x!=y for x,y in zip(a,b))==1
    if la>lb:a,b=b,a;la,lb=lb,la
    i=j=diff=0
    while i<la and j<lb:
        if a[i]==b[j]:i+=1;j+=1
        else:
            diff+=1;j+=1
            if diff>1:return False
    return True

class DeviceSignals:
    def __init__(self,table,channels,program=None):
        self.table=table
        self.fixed={a:k for k in channels for a in channel_words(k)
                    if not k.startswith('input') or int(k[5:])<=16 or k in table}
        self.lookup=defaultdict(set)
        for k,fields in table.items():
            if k not in channels:continue
            for label in fields.values():
                x=word(label)
                if not safe_label(x) or x in ('预监','主输出','take','pgm','pvw','双窗','双视窗'):continue
                n=camera(x)
                for a in (camera_words(n) if n else [x,x.replace('的','')]):
                    if a and a not in self.fixed:self.lookup[a].add(k)
                if re.fullmatch(r'.+(?:嘉宾|记者|连线)',x) and '的' not in x:
                    self.lookup[x[:-2]+'的'+x[-2:]].add(k)
        # 同一地区/前缀下的角色叫法互通：如「新加坡的专家 / 新加坡专家」→ 新加坡记者。
        # 只扩展已被真机名称确认的前缀，冲突交给 conflicts 报出。
        ROLE_SUFFIX=('主持人','记者','嘉宾','连线','专家','老师','代表','研究员','分析师')
        extra={}
        for k,fields in table.items():
            if k not in channels:continue
            for label in fields.values():
                x=word(label)
                if not safe_label(x):continue
                for suf in ROLE_SUFFIX:
                    if x.endswith(suf) and len(x)>len(suf)+1:
                        base=x[:-len(suf)]
                        for target_suf in ROLE_SUFFIX:
                            for variant in (base+target_suf,base+'的'+target_suf):
                                if variant in self.fixed or camera(variant) or variant in self.lookup:continue
                                extra.setdefault(variant,set()).add(k)
                        break
        for variant,ids in extra.items():self.lookup[variant].update(ids)
        self.unresolved={}
        if program:
            # Resolve roles against original observations, never against other derived aliases.
            observed={x:set(ids) for x,ids in self.lookup.items()}
            for role,name in NAMES.items():
                if role.startswith('M'):continue
                canonical=word(name)
                route=program.get('routes',{}).get(role,canonical)
                ids=observed.get(route,set())
                if route in self.fixed:
                    ids={self.fixed[route]} if self.fixed[route] in table else set()
                spoken={x for x,k in program['aliases'].items() if k==role}
                if role in PEOPLE:
                    spoken.update(x for x,k in MAP.items() if k==role and not camera(x) and x not in self.fixed)
                for alias in spoken:
                    if alias in self.fixed or camera(alias) or not safe_label(alias):continue
                    if role in program.get('routes',{}) and not ids:
                        self.unresolved[alias]=route
                        self.lookup.pop(alias,None)
                    elif ids:self.lookup[alias].update(ids)
            from channel_plan import labels_for
            for k,row in program.get('allocation',{}).items():
                for label in labels_for(row):
                    x=word(label)
                    if x in self.fixed or camera(x):continue
                    if k not in table or k not in channels:
                        self.unresolved[x]=k
                        self.lookup.pop(x,None)
                    else:
                        self.lookup[x].add(k)
        self.aliases={**self.fixed,**{x:next(iter(v)) for x,v in self.lookup.items() if len(v)==1}}
        self.conflicts={a:sorted(ids) for a,ids in self.lookup.items() if len(ids)>1}

    def resolve(self,label,window=False):
        x=word(label)
        # 口语填充词：呃/嗯/啊/额/那个/这个 等不影响实体
        x=re.sub(r'^(?:呃|嗯|啊|额|唉|那个|这个|就是)+','',x)
        x=re.sub(r'(?:呃|嗯|啊|额)+$','',x)
        n=camera(x)
        if n:x='cam'+n
        if x in self.unresolved:raise ValueError('节目绑定 '+self.unresolved[x].upper()+' 未同步，请核对真机信号表')
        if x in self.conflicts:raise ValueError(x.upper()+' 重名 · '+', '.join(self.conflicts[x]))
        k=self.aliases.get(x)
        if not k and '的' in x and re.fullmatch(r'.+的(?:主持人|嘉宾|记者|连线|专家|老师|代表|研究员|分析师)',x):
            y=x.replace('的','')
            if y in self.conflicts:raise ValueError(y+' 重名 · '+', '.join(self.conflicts[y]))
            k=self.aliases.get(y)
        if not k:
            # 角色后缀互换：新加坡的专家 → 新加坡记者 / 新加坡的记者
            m=re.fullmatch(r'(.+?)的?(主持人|嘉宾|记者|连线|专家|老师|代表|研究员|分析师)',x)
            if m:
                ids=set()
                for suf in ('主持人','记者','嘉宾','连线','专家','老师','代表','研究员','分析师'):
                    for variant in (m[1]+suf,m[1]+'的'+suf):
                        if variant in self.conflicts:raise ValueError(variant+' 重名 · '+', '.join(self.conflicts[variant]))
                        if variant in self.aliases:ids.add(self.aliases[variant])
                if len(ids)==1:k=next(iter(ids))
                elif len(ids)>1:raise ValueError(x.upper()+' 重名 · '+', '.join(sorted(ids)))
        if not k and len(x)>=3:
            # 语音同音/近形纠错：只接受唯一的一字之差候选（如 财经小编 → 财经小片）
            cand=[lid for label,lid in self.aliases.items() if len(label)>=3 and _edit1(x,label)]
            if len(set(cand))==1:k=cand[0]
        if not k:raise ValueError(x.upper()+' 未同步或未登记，请核对真机信号表')
        if window and k.startswith('v'):raise ValueError('当前窗位只允许输入或播放器')
        return k

    def rows(self):
        rows={}
        for x,k in self.aliases.items():rows.setdefault(k,[]).append(x)
        return [dict(id=k,labels=list(dict.fromkeys(self.table.get(k,{}).values())),words=v,
                     observed=k in self.table) for k,v in rows.items()]

def show_context(st,cue,device=None):
    program=st['program']
    common=dict(信号分配表=program.get('allocation',{}),节目绑定=program.get('routes',{}),节目=program['title'],默认双窗=program['me'],串联单计划=cue,
                包装计划=dict(标题=TITLES,人名条=PEOPLE),素材计划={k:v for k,v in NAMES.items() if k.startswith('V')})
    if device is not None:
        return dict(common,模式='真机',设备=device,说明='计划仅作参考，未回读的素材、包装、音频和模板未知。')
    return dict(common,模式='模拟',信号=NAMES,别名=sim_aliases(program),主输出=st['pgm'],预监=st['pvw'],
                模板=st['me'],底板=program['bg'],包装=st['gfx'],当前素材=st['clip'],播放中=st['playing'],
                静音=st['mute'],音量=st['db'],母线=st['sends'])
