"""Pure parsing and a deterministic simulator. No network access."""
import json,re,unicodedata
from pathlib import Path
if __package__:
    from .tricaster import SOURCE
else:
    from tricaster import SOURCE

ROOT=Path(__file__).resolve().parent
def norm(s):
    return re.sub(r'[，,。!！、\s]','',unicodedata.normalize('NFKC',s).lower())
people={'input1':'林岚','input2':'林岚','input3':'周遥','input4':'何宁','input5':'陈川'}
sources={}
aliases={}
for key,name,*other in json.loads((ROOT/'sources.json').read_text(encoding='utf-8-sig')):
    if not SOURCE.fullmatch(key) or key in sources:raise ValueError('无效或重复信号 '+key)
    sources[key]=name
    for word in [key,name,*other]:
        k=norm(word)
        if not k or aliases.setdefault(k,key)!=key:raise ValueError('别名冲突 '+word)

# Extended TC2 input IDs are addressable only after a live name read in Lab.
for i in range(17,45):
    sources['input'+str(i)]='输入'+str(i)
    aliases['input'+str(i)]='input'+str(i)

def label(k):
    return sources.get(k,k.upper())
def resolve(k,sim):
    if sim and k in ('小片一','消费观察','一号片'):return 'ddr1'
    if k not in aliases:raise ValueError('无法唯一匹配信号，请按信号表重新指定')
    return aliases[k]

def parse(text,sim,pvw):
    s=norm(text)
    s=re.sub(r'^(?:直接|马上|立刻|现在就|现在|赶紧|快|先)+','',s)
    s=re.sub(r'(?<![a-z])m([1-8])',r'me\1',s)
    s=re.sub(r'me([一二三四五六七八])',lambda m:'me'+str('一二三四五六七八'.index(m[1])+1),s)
    if s in ('人工接管','转手动','停止自动控制','先别切','取消','暂停自动执行'):return ('stop',)
    if s in ('现在播的谁','查状态','预监是什么','主输出是什么','现在什么画面'):return ('status',)
    if not s or re.search('吗|呢|没有|是不是|如何|怎么|如果|假如|他说|试试|测试|别|不要|不许|等下|等一下|算了|[?？]|还是|切了吗',s):
        raise ValueError('疑问、条件或否定未消歧，保持现状')
    s=re.sub('^(麻烦你|请帮我|帮我|请|给我)','',s)
    m=re.fullmatch('切(?:一机|二机|三机)(?:不对|说错了)切(.+)',s)
    if m:s='切'+m[1]
    if s in ('切预监','预监切出去','切出预监','硬切当前预监','take'):return ('take',pvw)
    if sim:
        m=re.fullmatch('(?:准备)?(?:双视窗|双框|双窗)(?:准备)?左(?:边)?(.+?)右(?:边)?(.+?)(?:准备)?',s)
        if m:
            a,b=[resolve(k,sim) for k in m.groups()]
            if a==b or not all(k.startswith('input') for k in (a,b)):raise ValueError('请选择两路不同输入')
            return ('layout',a,b)
        if s in ('双窗切稳两秒后上两边姓名条','双框上屏等两秒出左右名条'):return ('delay','v1','双窗姓名条',2,8)
        if s in ('等我手切小片一再推声上对应标题','我切小片一跟声跟条','片子我动你跟着出声出字'):return ('follow','ddr1')
        m=re.fullmatch('(.+?)(?:切稳|切出|上屏)(?:后)?(?:过|等)?([一两二三四五1-9])秒(?:后)?(?:再)?(?:上|打)(标题一|姓名条|人名条)(?:挂八秒)?',s)
        if m:
            d={'一':1,'二':2,'两':2,'三':3,'四':4,'五':5}.get(m[2],m[2])
            return ('delay',resolve(m[1],sim),m[3],int(d),8)
        m=re.fullmatch(r'(.+?)(?:声音|推子)?(?:再)?(加|减|低|降|调到)(负|-)?(半|一|两|二|三|四|五|六|[0-9]{1,2}(?:\.[0-9])?)(?:个)?(?:分贝|db)',s)
        if m:
            x=float(dict(zip('半一两二三四五六',[.5,1,2,2,3,4,5,6])).get(m[4],m[4]))
            if m[3] and m[2]!='调到':raise ValueError('请确认增减方向')
            if m[3] or m[2] in ('低','减','降'):x=-x
            if m[2]!='调到' and abs(x)>6:raise ValueError('单次增量超过 6 dB')
            return ('set' if m[2]=='调到' else 'delta',resolve(m[1],sim),x)
    m=re.fullmatch('(?:准备|预备|预切|预监给|预监)(.+)',s) or re.fullmatch('(.+?)(?:准备|放预监|上预监|上pvw|单人备一下)',s)
    if m:return ('preview',resolve(m[1],sim))
    if sim and s in ('上标题一','播一号标题','打出消费新变化标题','下标题一','撤一号标题'):
        return ('title','off' if s.startswith(('下','撤')) else 'on')
    m=re.fullmatch('(?:硬切|切到|切回|切|回)(.+)',s)
    if m:return ('take',resolve(m[1],sim))
    raise ValueError('未匹配支持的完整口令，没有执行。可用信号卡预监后再切。')

def describe(a):
    k=a[0]
    if k=='layout':return f'蓝版双窗 → 预监　左 {label(a[1])} · 右 {label(a[2])}'
    if k=='delay':return f'下次切稳 {label(a[1])} 后 {a[3]} 秒上{a[2]}，显示 8 秒'
    if k=='title':return ('播出' if a[1]=='on' else '撤下')+' · 标题一《消费新变化》'
    if k=='follow':return '下次手切 DDR1 → 跟随片声与《消费观察》片条'
    if k in ('delta','set'):return label(a[1])+(' 调至 ' if k=='set' else ' 调整 ')+f'{a[2]:+g} dB，不改静音'
    return ('送预监' if k=='preview' else '硬切预监至主输出')+' · '+label(a[1])+' / '+a[1].upper()

class Studio:
    def __init__(self):
        self.rows=('input1','input2',True)
        self.layout=[]
        self.levels={k:-12 for k in sources}
        self.clear()
    def clear(self):
        self.task=None
        self.gfx=''
        self.sound=False
    def apply(self,a,now):
        k,t=a[:2]
        if k=='preview':self.rows=self.rows[0],t,True
        elif k=='title':
            if self.task:raise ValueError('联动已占用此层，请先取消联动')
            if t=='off' and self.gfx!='消费新变化':raise ValueError('未播出标题一')
            self.gfx='消费新变化' if t=='on' else ''
        elif k=='layout':
            if self.rows[0]=='v1':raise ValueError('合成一在播，禁止改窗')
            if self.task and self.task['target']=='v1':self.clear()
            self.layout=list(a[1:])
            self.rows=self.rows[0],'v1',True
        elif k in ('delta','set'):
            v=a[2]+(self.levels[t] if k=='delta' else 0)
            if not -50<=v<=6:raise ValueError('推子目标越界')
            self.levels[t]=round(v,1)
        elif k in ('delay','follow'):
            if self.task or self.gfx or self.rows[0]==t:raise ValueError('图层已占用、已有联动或目标已在播，请先检查')
            if t=='v1' and not self.layout:raise ValueError('请先准备双窗')
            title='消费观察' if k=='follow' else a[2]
            if title=='双窗姓名条':
                if any(v not in people for v in self.layout):raise ValueError('缺少核准姓名')
                title=' | '.join(label(v)+' · '+people[v] for v in self.layout)
            if title in ('姓名条','人名条'):
                if t not in people:raise ValueError('缺少核准姓名')
                title=label(t)+' · '+people[t]
            if title=='标题一':title='消费新变化'
            self.task=dict(target=t,stage='等待入场',deadline=now+30,title=title,
                           delay=0 if k=='follow' else a[3],follow=k=='follow')
        elif k=='take':
            if t!=self.rows[1] or t==self.rows[0]:raise ValueError('请先把另一来源送入预监')
            self.rows=t,self.rows[0],True
            p=self.task
            if p and p['stage']!='等待入场':self.clear()
            elif p and p['target']==t:
                p.update(stage='延时上条',deadline=now+p['delay'])
                self.tick(now)
    def tick(self,now):
        p=self.task
        if not p or now<p['deadline']:return
        if p['stage']=='延时上条' and now-p['deadline']<=.1 and self.rows[0]==p['target']:
            self.gfx=p['title']; self.sound=p['follow']
            p.update(stage='随片显示' if self.sound else '等待撤条',deadline=now+8 if not self.sound else 1e15)
        else:self.clear()
