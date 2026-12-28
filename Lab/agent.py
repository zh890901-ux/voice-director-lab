"""Director Lab. Deterministic local planner, no hardware imports."""
from pathlib import Path
import json
import re, unicodedata, copy, time, secrets

from channel_plan import assignments,load_profiles
from signals import sim_aliases,MAP, NAMES, PEOPLE, TITLES, digits
def nm(k):return NAMES.get(k,k)
def clean(s):
    s=unicodedata.normalize('NFKC',s).lower()
    s=re.sub(r'[，,、。！!\s；;：:]+','',s).replace('m/e','me').replace('米易','me').replace('艾美','me')
    s=s.replace('再低半个分贝','低0.5分贝').replace('两个分贝','两分贝').replace('半个分贝','0.5分贝').replace('半分贝','0.5分贝')
    s=digits(s)
    for i,c in enumerate('零一二三四五六七八九'):s=s.replace(c,str(i))
    s=s.replace('两秒','2秒').replace('两分贝','2分贝').replace('两机','2机').replace('两边','左右').replace('双视窗','双窗').replace('双框','双窗').replace('两分屏','双窗').replace('2分屏','双窗').replace('三分屏','3窗').replace('3分屏','3窗').replace('四分屏','4窗').replace('4分屏','4窗').replace('三视窗','3窗').replace('3视窗','3窗').replace('三框','3窗').replace('四视窗','4窗').replace('4视窗','4窗').replace('四框','4窗').replace('两视窗','双窗').replace('两窗','双窗')
    s=re.sub(r'(\d+)s',r'\1秒',s)
    s=s.replace('抠绿','绿幕抠像').replace('扣绿','绿幕抠像').replace('叠加背景','背景用').replace('做底','做背景').replace('两个窗','双窗').replace('小片儿','小片')
    s=re.sub('^(?:导播|那个|麻烦你|麻烦|请你|请|给我|帮忙|帮我|咱们|来|先|把|我这边|现在)+','',s)
    return re.sub('(?:谢谢|辛苦了|就行了|就行)$','',s)
def src(s):
    s=re.sub('^(?:给|放(?!映)|用|上(?!海)|是|接|拿|把|放上|是用|换成|改成|切到|要|配|给到)+','',s)
    s=re.sub('(?:的画面|这路|这个信号|信号|单人|的声音|声音|推子|话筒|这条片子|这条片|这条|这路声)$','',s)
    if re.fullmatch(r'(?:播放器|播放机|ddr)\d*',s) and s not in MAP:
        raise ValueError('请指定已登记的播放器编号（DDR1 至 DDR4）')
    if s not in MAP:raise ValueError('信号不唯一或未登记，请说具体名称或编号（'+s[:18]+'）')
    return MAP[s]
PROGRAM_PATH=Path(__file__).with_name('节目信息.json')
def program_config(raw):
    if not isinstance(raw,dict) or raw.get('me') not in tuple('M'+str(i) for i in range(1,9)) or raw.get('bg') not in ('蓝版','红版','金融街','夜景','财经演播室'):
        raise ValueError('请选择双窗默认模板')
    title=raw.get('title','')
    if not isinstance(title,str) or not 1<=len(title.strip())<=60:raise ValueError('请填写节目名称')
    rows=raw.get('aliases')
    if not isinstance(rows,dict) or len(rows)>80:raise ValueError('别名表最多 80 项')
    aliases={}
    for name,k in rows.items():
        x=clean(name)
        if not re.fullmatch('[a-z0-9一-龥]{1,24}',x) or re.search('切|取消|然后|准备|不要|左|右|双窗|上屏|播出|别|不|me[0-9]',x) or k not in NAMES or k.startswith('M'):
            raise ValueError('无效的双窗别名或信号 '+name[:24])
        if MAP.get(x,k)!=k or x in aliases:raise ValueError('别名重复或与固定信号冲突 '+name)
        aliases[x]=k
    routes=raw.get('routes',{})
    if not isinstance(routes,dict) or any(k not in PEOPLE or not isinstance(v,str) or not re.fullmatch(r'(?:cam|input)(?:[1-9]|[1-3][0-9]|4[0-4])|ddr[1-4]',v) for k,v in routes.items()):
        raise ValueError('角色绑定仅接受 CAM1–44、INPUT1–44 或 DDR1–4')
    return dict(title=title.strip(),me=raw['me'],bg=raw['bg'],aliases=aliases,routes=routes,allocation=assignments(raw.get("allocation",{})))

PROFILES,ACTIVE=load_profiles(PROGRAM_PATH,program_config)
PROGRAM=PROFILES[ACTIVE]
def window_source(x,st):
    x=re.sub('^(?:把|将|给|放在|放到|放|接|用|是|安排|摆上|来)+','',x)
    if st['program'].get('allocation'):
        registry=sim_aliases(st['program'])
        if x in registry:return registry[x]
        if x in MAP or x in st['program']['aliases']:raise ValueError('节目分配与模拟信号重名，请核对分配表')
    if x in st['program']['aliases']:return st['program']['aliases'][x]
    return src(x)

def join_windows(s):
    # Only join two complementary placements. Leave all following actions intact.
    pos=r'(?:双窗)?的?([左右])(?:边|侧|窗)?'
    obj=r'(?:把|将)?(.{1,26}?)'
    sep=r'(?:然后再|然后|接着|再|同时|并且|和|跟|并)?'
    dest=r'(?:给我)?(?:放在|放到|摆在|摆到|安排在|搁在|放|在|去|到)'
    prefix=r'((?:准备|用|预监)?(?:me[1-8])?(?:准备)?)(?:双窗)?'
    if '双窗' not in s:return s
    q=re.match(prefix+obj+dest+pos+sep+obj+dest+pos,s)
    if q:
        lead,u,a,v,b=q.groups()
        if a==b:raise ValueError('两个信号指定了同一侧，请调整窗位')
        if re.search('然后|切|不要|取消|播出|等待|别|上屏|不对',u+v):raise ValueError('窗位内包含其他动作，请分开确认')
        slots={a:u,b:v}
        return lead+'双窗左'+slots['左']+'右'+slots['右']+s[q.end():]
    s=re.sub(r'然后(?:再)?(?=(?:双窗)?的?[左右](?:边|侧|窗)?(?:放|接|用|是|给))','',s)
    s=re.sub(r'双窗的(?=[左右])','双窗',s)
    s=re.sub(r'([左右](?:边|侧|窗)?[^然]{1,24}?)双窗(?=[左右])',r'\1',s)
    return s

def choose_double(st):
    busy=paths(st,st['pgm']) | {j['k'] for j in st['jobs']}
    for k,scene in st['me'].items():
        if scene['kind']!='双窗':busy.update(paths(st,k))
    for k in (st['pvw'],st.get('last_double')):
        if k not in busy and st['me'].get(k,{}).get('kind')=='双窗':return k,'沿用已确认双窗'
    for k in dict.fromkeys([st['program']['me'],'M1','M2']):
        if int(k[1])<=count(st) and k not in busy and st['me'].get(k,{}).get('kind','双窗')=='双窗':
            return k,'节目默认' if k==st['program']['me'] else '默认占用，使用备用'
    raise ValueError('ME1、ME2 均被占用，请指定可用 M/E')

def new(profile='TC1'):
    return dict(program=copy.deepcopy(PROGRAM),profile=profile,pgm='H',pvw='B',me={},gfx={},db={k:-12 for k in list(NAMES)+['MASTER','AUX1','AUX2','AUX3']},mute={k:k!='H' for k in NAMES},sends={},jobs=[],clip='',playing=False,follow='',cue=1,history=[],policy='建议',generation=0)
def count(state):return {'TC1':4,'2 Elite':8,'Mini X / 4K':4,'Mini Go':2}[state['profile']]
def paths(st,k,chain=()):
    if k in chain:raise ValueError('M/E 嵌套形成循环')
    if not k.startswith('M'):return {k}
    if k not in st['me']:raise ValueError(nm(k)+' 尚未准备，请先配置场景')
    r={k}
    for v in st['me'][k]['slots'].values():r.update(paths(st,v,chain+(k,)))
    return r
def addstep(a,op,desc,**kw):
    a.append({'op':op,'desc':desc,**kw})
def match(pattern,s):return re.fullmatch(pattern,s)
def bus(x):
    return re.sub('^(?:返送|辅助|aux)([123])$',r'AUX\1',x) if x not in ('主输出','主混音','主母线','总输出','master') else 'MASTER'
BUS='(?:主输出|主混音|总输出|主母线|master|(?:辅助|返送|aux)[123])'
BG='(?:蓝版|蓝色|蓝色背景|蓝底|蓝|红版|红色|红底|红|财经演播室|虚拟演播室|金融街|发布厅|行情|大屏|夜景|城市夜景|演播室|新闻中心|数据大屏|财经|市场大屏|交易大厅)'
def layout(s,st,a):
    m=re.match('(?:在|用|给|让|备|预监|准备|预备)?me([1-8])',s)
    target='M'+m[1] if m else 'M1'
    why='口令指定' if m else '默认'
    if not m and re.search('双窗|2窗',s) and re.search('左.+右|右.+左|和|跟|加',s) and not re.search('抠像|画中画|换位|对调|互换',s):
        target,why=choose_double(st)
    elif not m and re.search('换成|换位|对调|换边|右窗换|左窗换|换背景',s) and st['pvw'].startswith('M'):target=st['pvw']
    if int(target[1])>count(st):raise ValueError(st['profile']+' 的演练配置没有 '+nm(target))
    if target in paths(st,st['pgm']):raise ValueError('该 M/E 正在播出路径中，请另选空闲 M/E')
    if m:s=s[:m.start()]+s[m.end():]
    s=re.sub('^(?:在|让|把|给|用|到|上(?!海)|做个|做|预监|预备|备好|备个|备|准备|搭个|搭|来个|做1个|先|开个|设置|建个|建)+','',s)
    s=re.sub('(?:先别切|不要切出去|先不上屏|先不上|先别上|别上|只预监|放预监|送预监|上预监|准备|预备|备好|给我看看|预监)$','',s)
    tag=bool(re.search('名条|人名|姓名|角标',s))
    s=re.sub('(?:[左右]{0,2}分别|左右|各自|各|两侧|并|同时|顺便|再|把|预配|配上|带上|配|带|挂|上|打|加|叠加|出|对应的|对应|各自的|各自|按人)*(?:姓名条|人名条|名条|人物条|人名|姓名)(?:跟人|也跟着换)?$','',s)
    old=copy.deepcopy(st['me'].get(target,{}))
    bg=None
    b=re.search('(?:用|换成|换|改成|背景用|背景换成|背景改成|背景换|底图用|底板用|底图|底板|背景)('+BG+')(?:做背景|当背景|为背景|背景|底板|底图|版)?',s)
    if not b:b=re.search('('+BG+')(?:做背景|当背景|为背景|背景|底图|底板)',s)
    if b:
        bg=b[1].replace('背景','')
        s=s[:b.start()]+s[b.end():]
    s=s.strip('的').replace('左边','左').replace('右边','右').replace('左侧','左').replace('右侧','右').replace('中间','中').replace('左框','左窗').replace('右框','右窗')
    slots={};kind='';key=False
    
    if s in ('左右对调','双窗换边','左右换位','双窗左右对调','双窗左右换位','交换左右窗','左右互换','双窗左右互换','左右换位条跟人'):
        if old.get('kind')!='双窗':raise ValueError('预监尚无双窗')
        slots={'左':old['slots']['右'],'右':old['slots']['左']};kind='双窗'
    elif (q:=match('(?:双窗|2窗)?(?:准备)?右窗?(.+?)左窗?(.+?)(?:双窗)?',s)):
        slots={'左':window_source(q[2],st),'右':window_source(q[1],st)};kind='双窗'
    elif (q:=match('(?:双窗)?([左右])窗?(?:换成|改成|换|改|替换成|给)(.+)',s)):
        if old.get('kind')!='双窗':raise ValueError('请先准备双窗')
        slots=old['slots'];slots[q[1]]=window_source(q[2],st);kind='双窗'
    elif not s and old and bg:
        slots=old['slots'];kind=old['kind'];key=old['key']
    elif re.search('绿幕|蓝幕|抠像|抠图|抠出来|抠掉|livematte|扣像',s):
        key=True;kind='色键';s=s.replace('扣像','抠像')
        s=re.sub('(?:前景|抠像|抠图|抠出来|绿幕|蓝幕|livematte|打开|开启|启用|抠掉|人物|作为|作前景|做前景|的|叠加到|叠到|叠加|合成到|放到|放在|再|换上|并|加上)','',s)
        if not bg:raise ValueError('缺少背景，请指定“背景用金融街”')
        slots={'前景':src(s)}
    elif (q:=match('(?:画中画)?(?:大图|大窗|主画面|底|大屏)(.+?)(?:右上|右下|左上|左下)?(?:小窗|小图|画中画)(.+)',s)):
        slots={'大图':src(q[1]),next((x for x in ['右上','右下','左上','左下'] if x in s),'右上'):src(q[2])};kind='画中画'
    elif (q:=match('(?:4窗|4框)?左上(.+?)右上(.+?)左下(.+?)右下(.+)',s)):
        slots=dict(zip(['左上','右上','左下','右下'],map(src,q.groups())));kind='四窗'
    elif (q:=match('(?:3窗|3框)?左(.+?)中(.+?)右(.+)',s)):
        slots=dict(zip(['左','中','右'],map(src,q.groups())));kind='三窗'
    elif (q:=match('(?:双窗|2窗)?(?:准备)?左窗?(.+?)右窗?(.+?)(?:双窗)?',s)):
        slots={'左':window_source(q[1],st),'右':window_source(q[2],st)};kind='双窗'
    elif (q:=match('双窗(.+?)(?:和|跟|加)(.+)',s)):
        slots={'左':window_source(q[1],st),'右':window_source(q[2],st)};kind='双窗'
    else:raise ValueError('请明确窗位和信号，例如“ME2 双窗，左主持人右上海记者”')
    if len(set(slots.values()))!=len(slots):raise ValueError('两个窗指向同一信号，请核实')
    if st['profile']=='Mini Go' and any(x.startswith('M') for x in slots.values()):raise ValueError('Mini Go 演练配置不允许 M/E 再进入')
    if len(slots)>2 and st['profile'].startswith('Mini'):raise ValueError('Mini 多窗需验证预合成模板')
    tag=tag or (old.get('tag',False) and old.get('kind')==kind)
    if kind=='双窗':
        st['last_double']=target
        bg=bg or (old.get('bg') if old.get('kind')==kind else None) or st['program']['bg']
    data=dict(kind=kind,slots=slots,bg=bg or old.get('bg','蓝版'),key=key,tag=tag)
    st['me'][target]=data
    paths(st,target)
    addstep(a,'me.reserve',nm(target)+' · '+why+' · 准备'+kind,target=target)
    if key:addstep(a,'key.preset','加载 '+nm(slots['前景'])+' 的 LiveMatte 演练预置，检查溢色和边缘',target=slots['前景'])
    addstep(a,'me.background','底板 · '+data['bg'],target=target,bg=data['bg'])
    for pos,k in slots.items():addstep(a,'me.assign',pos+' ← '+nm(k)+' ['+k+'] '+PEOPLE.get(k,''),target=target,slot=pos,source=k)
    if tag:
        if any(k not in PEOPLE for k in slots.values()):raise ValueError('部分窗没有审定姓名，不能配人名条')
        data['names']={p:PEOPLE[k] for p,k in slots.items()}
        addstep(a,'gfx.bind','按窗位绑定 · '+' / '.join(p+' '+v for p,v in data['names'].items()),bindings=data['names'])
    st['pvw']=target
    addstep(a,'video.preview',nm(target)+' 送入预监，主输出保持',target=target)
def simstep(s,st,a):
    s=re.sub('^(?:提前|请|再|先|帮我|把|给我|接着|之后|然后|同时|顺便|接下来|最后)+','',s)
    if m:=match('(?:在)?(me[1-8]|dsk[1-4])(?:上)?(?:加上|叠加|叠|上|挂上|放上|打上|打出|撤下|撤|下)(标题[1-4]|栏目角标|角标|行情条|快讯条|台标)',s):
        obj=m[1];item=m[2];off='撤' in s or '下' in s
        if item=='台标':raise ValueError('台标是保护层')
        title=TITLES['T'+item[-1]] if item.startswith('标题') else item
        if obj.startswith('me'):
            k=src(obj)
            if k not in st['me']:raise ValueError('该 M/E 尚未配置')
            if k in paths(st,st['pgm']):raise ValueError('该 M/E 正在播出，不直接修改在线键')
            shelf=st['me'][k];key='overlay'
        else:
            k=obj.upper();key=k;shelf=st['gfx']
            if st['profile'].startswith('Mini') and int(k[-1])>2:raise ValueError('Mini 演练仅配置两个 DSK')
        if off:
            if shelf.get(key)!=title:raise ValueError('指定图层与实际内容不符')
            shelf.pop(key)
        else:
            if shelf.get(key):raise ValueError('图层已有内容，必须先核对撤下')
            shelf[key]=title
        addstep(a,'gfx.layer.off' if off else 'gfx.layer.on',nm(k)+(' 撤下 ' if off else ' 叠加 ')+title,target=k,title=title);return
    if s in ('别动','暂停自动执行','人工接管','转手动','先别切','别切','不要切','等下别动','取消联动','取消刚才的联动','刚才那条取消','撤销延时','取消'):
        st['jobs']=[];addstep(a,'plan.cancel','取消尚未触发的联动，保持当前声画');return
    if s in ('现在播的谁','现在播什么','查状态','看1下预监','主输出是什么','哪些信号在播','查tally','现在什么画面','预监是什么'):
        addstep(a,'video.status','播出 '+nm(st['pgm'])+' · 预监 '+nm(st['pvw'])+' · 可见 '+','.join(map(nm,sorted(paths(st,st['pgm'])))));return
    if s in ('下条是什么','下1条是什么','目前到哪了','当前流程','下个环节是什么'):
        addstep(a,'cue.query','串联单 C%02d'%(st['cue']+(s.startswith('下'))));return
    if (m:=match('(?:串联单|流程|游标)?(?:跳到|定位到|转到|走到)(?:第|c)?([0-9]{1,2})(?:条|项)?',s)):
        if not 1<=int(m[1])<=45:raise ValueError('串联单超出范围')
        st['cue']=int(m[1]);st['jobs']=[];addstep(a,'cue.move','定位 C%02d，取消旧等待，不切画面'%st['cue'],cue=st['cue']);return
    if s in ('插入快讯保留返回点','临时插入快讯','插播快讯','先插快讯保留返回点'):
        st['history'].append(st['cue']);st['jobs']=[];st['cue']=16
        addstep(a,'cue.insert','保留返回点，暂存 C16 快讯，主输出不变');return
    if s in ('恢复原流程','回到插播前流程','回刚才返回点','恢复串联单'):
        if not st['history']:raise ValueError('没有返回点')
        st['cue']=st['history'].pop();addstep(a,'cue.resume','恢复 C%02d，不复活旧计划'%st['cue']);return
    if s in ('开始录制','开录','停录','结束录制','停推流','开始推流','停止推流','停播','切黑','切黑场','淡黑','清屏','撤所有包装','全下','停机'):
        raise ValueError('高影响操作，只允许设备面板人工处理')
    if m:=match('(?:查|查1下|看下|看1下|检查)?(.+?)(?:现在)?(?:的)?(?:声音开了吗|开麦了吗|有声音吗|有声没|声音状态|推子多少|开着吗|有没有送出|静音吗|返送现在有声没)',s):
        k=bus(m[1]);k=k if k in st['db'] else src(m[1])
        addstep(a,'audio.status',nm(k)+' · '+str(st['db'][k])+' dB · '+('静音' if st['mute'].get(k) else '未静音')+' · 未采集电平',target=k);return
    if s in ('查主输出响度','主输出响度多少','查主混音lufs','看下主输出响度','查1下主输出响度','主输出响度报1下'):
        addstep(a,'loud.read','没有 PCM，响度未知，保持推子');return
    if m:=match('(.+?)(?:开响度建议|启用响度监测|开自动响度微调|自动调节响度|停自动调音|冻结响度|响度改手动)',s):
        k=src(m[1]);st['policy']='冻结' if re.search('停|冻结|手动',s) else '仅建议'
        addstep(a,'loud.policy',nm(k)+' · '+st['policy']+'，无有效测量不写推子',target=k);return
    if m:=match('(.+?)(?:切稳|切出|切出去|全屏|上屏|到主画面)(?:以后|之后|后)?(?:过|等|延时|延迟)?([0-9]{1,2})秒(?:以后|之后|后)?(?:再)?(?:上|出|给|挂|打|打出|分别上)(?:对应的|他的|她的|左右|对应)?(标题[1234]|人名条|名条|姓名条|包装)(?:(?:挂|留|显示|持续|保留)([0-9]{1,2})秒(?:后)?(?:再)?(?:收掉|撤掉|收|撤)?)?',s):
        k=st['pvw'] if m[1]=='双窗' else src(re.sub('^切到','',m[1]))
        if m[1]=='双窗' and st['me'].get(k,{}).get('kind')!='双窗':raise ValueError('预监未绑定双窗')
        paths(st,k)
        if st['jobs']:raise ValueError('已有联动占用包装层，请先取消')
        if m[3].startswith('标题'):title=TITLES['T'+m[3][-1]]
        elif k.startswith('M'):
            slots=st['me'][k]['slots']
            if any(v not in PEOPLE for v in slots.values()):raise ValueError('窗内有未登记人物')
            title=' / '.join(p+' '+PEOPLE[v] for p,v in slots.items())
        elif k in PEOPLE:title=PEOPLE[k]
        else:raise ValueError('无对应人物或包装')
        d,h=int(m[2]),int(m[4] or 8)
        if not 0<=d<=30 or not 1<=h<=60:raise ValueError('请确认延时和显示时长')
        if k==st['pgm']:raise ValueError('目标已经在播，请先切离再安排本次入场')
        st['jobs']=[dict(k=k,d=d,h=h,title=title,phase='等待入场',owner='timer')]
        addstep(a,'event.wait','等人工切稳 '+nm(k)+'，不代切',target=k)
        addstep(a,'timer.delay','保持可见 '+str(d)+' 秒，切离取消',seconds=d)
        addstep(a,'gfx.on','显示 '+title,title=title)
        addstep(a,'gfx.off','显现 '+str(h)+' 秒后撤本次图层',seconds=h);return
    if m:=match('(?:等我|我|待会我|1会我|等我手动|等我手|我来|稍后我)(?:手动|手)?切(?:到|上)?(.+?)(?:后|以后|再|切完|你|你帮我|自动|帮我)*(?:推声|给声|开片声|跟声|推起声音|出声|声音跟上)(?:和|并|再|跟|上|挂|带|出|还有|加)*(?:对应的|对应|配套)?(?:标题|片条|字)(?:片尾我回|片尾我切|别自动回)?',s):
        k=src(m[1])
        if not k.startswith('V') or st['jobs'] or k==st['pgm']:raise ValueError('请核对片源和已有联动')
        st['clip']=k
        st['jobs']=[dict(k=k,d=0,h=0,title=nm(k),phase='等待入场',owner='clip')]
        for op,desc in [('clip.check','核对素材 '+nm(k)+' 与播放实例'),('event.wait','等导播手切，不代切'),('audio.follow','片声由原生 AFV 负责，禁止二次推声'),('gfx.on','按素材关联上条 '+nm(k)),('clip.exit','手动切离后收片声并撤片条')]:addstep(a,op,desc,target=k)
        return
    if m:=match('(.+?)(?:还剩|剩|倒数|尾前)([0-9]+)秒(?:时)?(?:提醒我|提醒|提示我|撤片条|下条)',s):
        k=src(m[1])
        if not k.startswith('V'):raise ValueError('缺少片源')
        addstep(a,'clip.remaining','仅预演 · '+nm(k)+' 余时跨过 '+m[2]+' 秒'+('提醒' if '提' in s else '撤对应片条')+'，无时码不触发',target=k,seconds=int(m[2]));return
    if m:=match('(?:从)?(.+?)(不送|送到|送|给|往|撤出|退出|不要送|到)('+BUS+')(?:母线)?(?:(?:的)?(?:发送量)?(加|减|推|降|提高|降低)([0-9.]+)(?:分贝|db))?',s):
        k=src(m[1]);b=bus(m[3]);on=m[2] not in ('不送','不要送','撤出','退出')
        if on and k=={'AUX1':'S','AUX2':'K','AUX3':'E'}.get(b):raise ValueError('返送包含自身，阻止回授')
        if not on and m[4]:raise ValueError('同一发送既撤销又调节')
        delta=float(m[5] or 0)*(-1 if m[4] in ('减','降','降低') else 1)
        if abs(delta)>6:raise ValueError('发送调节超出范围')
        route=k+'→'+b;prior=st['sends'].get(route,{'db':0})
        st['sends'][route]={'enabled':on,'db':prior['db']+delta}
        addstep(a,'send.delta' if m[4] else 'send.on' if on else 'send.off',nm(k)+' → '+b+' · '+(f'{delta:+g} dB' if m[4] else '接通' if on else '断开')+'，输入推子不动',target=k,bus=b,db=delta);return
    if m:=match('(.+?)(?:的)?(?:声音|推子|声道|音量|母线)?(?:往下收|往上推|再|往下|往上)?(加|减|调到|推高|降低|下调|上调|给到|设为|调至|降|低|高|收|推|提高|小|大)(负|-)?([0-9]{1,2}(?:[.点][0-9])?)(?:分贝|db)',s):
        k=bus(m[1]);k=k if k in st['db'] else src(m[1]);x=float(m[4].replace('点','.'))
        absolute=m[2] in ('调到','给到','设为','调至')
        if not absolute and (m[3] or x>6):raise ValueError('增减方向冲突或幅度过大')
        if m[3] or m[2] in ('减','降','降低','下调','低','小','收') or '往下' in s:x=-x
        old=st['db'][k];v=x if absolute else old+x
        if not -50<=v<=6:raise ValueError('推子越界')
        st['db'][k]=v
        addstep(a,'audio.read','锁定 '+nm(k)+' 当前 '+str(old)+' dB，保留静音状态',target=k)
        addstep(a,('bus.' if k.startswith(('AUX','MASTER')) else 'audio.')+('set' if absolute else 'delta'),nm(k)+f' → {v:g} dB',target=k,db=x,value=v);return
    m=match('(?:开|关|打开|关闭|静音|恢复|收掉)(.+?)(?:的)?(?:声音|话筒|麦克风|母线|总输出|麦)',s) or match('(.+?)(?:声音|母线)?(?:开麦|闭麦|静音|解除静音|取消静音|开声音|先把麦关了|关麦)',s)
    if m:
        k=bus(m[1]);k=k if k in st['db'] else src(m[1])
        off=bool(re.search('关|闭|收掉|静音',s)) and not re.search('解除|取消|恢复',s)
        st['mute'][k]=off;addstep(a,'audio.mute' if off else 'audio.open',nm(k)+(' 静音' if off else ' 解除静音')+'，保持推子',target=k);return
    if m:=match('(?:上|打|播|挂|打出|出|撤|收|下|撤掉|收掉)(?:第)?(?:标题([1-4])|([1-4])号标题|消费新变化标题)',s):
        key='T'+(m[1] or m[2] or '1');off=s.startswith(('撤','收','下'))
        if off and st['gfx'].get('标题')!=TITLES[key]:raise ValueError('当前图层并非指定标题')
        if not off and (st['jobs'] or st['gfx'].get('标题')):raise ValueError('标题层占用')
        if off:st['gfx'].pop('标题')
        else:st['gfx']['标题']=TITLES[key]
        addstep(a,'gfx.off' if off else 'gfx.on',('撤下' if off else '叠加')+' · '+TITLES[key],target=key);return
    if m:=match('(?:上|出|打|挂)(.+?)(?:的)?(?:姓名条|人名条|名条)',s):
        k=src(m[1])
        if k not in PEOPLE or k not in paths(st,st['pgm']):raise ValueError('人物不在播出路径，禁止错条')
        st['gfx'][k]=PEOPLE[k];addstep(a,'gfx.name','按当前人物位置叠加 '+PEOPLE[k],target=k);return
    if m:=match('(?:只给我|耳机|只在耳机)?(?:单听|监听)(.+?)(?:这1路|1路)?',s):
        k=src(m[1]);st['monitor']=k;addstep(a,'audio.solo','仅耳机单听 '+nm(k)+'，节目声保持',target=k);return
    if m:=match('(?:查|看|检查)(?:1下)?(.+?)(?:在哪个窗|在哪里|上屏了吗|的tally|的红灯)',s):
        k=src(m[1]);addstep(a,'video.status',nm(k)+' · '+('节目可见' if k in paths(st,st['pgm']) else '未播出')+' · '+('预监可见' if k in paths(st,st['pvw']) else '不在预监'),target=k);return
    if s in ('上栏目角标','上角标','挂栏目角标','撤角标','下角标','下栏目角标'):
        on=s.startswith(('上','挂'))
        if on:st['gfx']['角标']='全球市场'
        else:st['gfx'].pop('角标',None)
        addstep(a,'gfx.logo','栏目角标 '+('上屏' if on else '撤下'),enabled=on);return
    if m:=match('(?:暂停|继续播放|播放|停止播放|起播|查余时)(.+)',s):
        k=src(m[1])
        if st['clip']!=k or not k.startswith('V'):raise ValueError('请先准备该素材')
        if '查余时' in s:addstep(a,'clip.left','模拟无实际时码');return
        st['playing']=not s.startswith(('暂停','停'))
        addstep(a,'clip.play' if st['playing'] else 'clip.pause',s+'，不改变主切换行',target=k);return
    if m:=match('(?:硬切|切出|切到|切回|切|回|叠化到|溶到|淡切到)(.+?)(?:出去)?',s):
        k=st['pvw'] if m[1] in ('预监','当前预监','pvw','备好的双窗') else src(m[1])
        paths(st,k)
        if k==st['pgm']:raise ValueError('目标已在播')
        if st['pvw']!=k:addstep(a,'video.preview','先预监 '+nm(k),target=k)
        st['pgm'],st['pvw']=k,st['pgm'];st['generation']+=1
        for t in list(st['gfx']):
            if t in PEOPLE and t not in paths(st,k):st['gfx'].pop(t)
        addstep(a,'video.mix' if s.startswith(('溶','叠化','淡切')) else 'video.take','模拟切出 '+nm(k)+'，核对 Tally',target=k);return
    if s in ('预监切出去','预监硬切','take','走预监'):return simstep('切预监',st,a)
    s=re.sub(r'^((?:准备|预备|预监|用)?me[1-8](?:准备|预备|预监)?)(?=[左右])',r'\1双窗',s)
    if re.search('双窗|3窗|4窗|画中画|抠像|抠图|抠出来|绿幕|蓝幕|扣像|livematte|窗换|换位|换边|对调|换背景|背景换|左右互换|右边换|左边换',s):
        return layout(s,st,a)
    m=match('(?:预备|准备|预监给|预监|预切|备好|备|先给我备1下)(.+?)(?:放预监|上预监|送预监|先别切|别上)?',s) or match('(.+?)(?:放到预监|放预监|给我放预监|送预监|预备|准备|上预监|上pvw|单人备1下|就位|全屏准备)',s)
    if m:
        k=window_source(m[1],st);paths(st,k)
        if k.startswith('V'):
            st['clip']=k;st['playing']=False
            addstep(a,'clip.cue','定位 '+nm(k)+' 首帧，检查 Autoplay 和 AFV',target=k)
        st['pvw']=k;addstep(a,'video.preview',nm(k)+' 送预监，不切播',target=k);return
    raise ValueError('没把握的片段「'+s[:45]+'」，请补充动作、编号或窗位')
def compile_plan(text,state):
    s=clean(text);st=copy.deepcopy(state);a=[]
    try:
        s=re.sub(r'^(?:把)?([1-8]号机|主持人|上海记者|香港记者)(?:给我)?(?:搁|放|送)?(?:到)?预监(?:里|上)?$',r'准备\1',s)
        s=s.replace('连线准备','准备').replace('1会儿','1会').replace('1会我会切','1会我切').replace('切出画面','切出').replace('分别上对应的','上').replace('分别上左右','上').replace('分别给','上').replace('配套的','配套').replace('名字幕','名条')
        s=re.sub('(?:我来切|等我切|我手动切出|我手动切|我切出|我切|手切|切出|切稳|切出去|上屏)(?:双窗|双视窗)?(?:画面)?(?:之后|后)?(?:再)?(?:过|等|延迟)?([0-9]{1,2})秒(?:钟)?(?:以后|后)?(?:再)?(?:分别|左右|给他们|给两个人|把两个人的|给左右)*(?:上|挂|给|打出|打|出)(?:对应的|对应|两个人的|各自的|左右|两侧|各自)?(姓名条|人名条|名条|包装)',lambda m: '然后双窗切稳'+m[1]+'秒后上'+m[2] if '双窗' in s[:m.start()] and ('左' in s[:m.start()] or '和' in s[:m.start()]) else m[0],s)
        s=s.replace('然后然后','然后').replace('双窗然后双窗','双窗').replace('再把','然后把')
        s=s.replace('1号机位','1号机').replace('2号机位','2号机').replace('上海的记者','上海记者').replace('右边那个换成','右窗换成').replace('先给我备1下','准备').replace('先把','把').replace('先给我','').replace('给我放预监','放预监').replace('双窗备1下','双窗').replace('片子我动你跟着出声出字','我切小片1跟声上对应标题' if st['clip']=='V1' else '片源不明确')
        s=re.sub('^还剩几秒(.+)','查余时'+s[5:],s)
        s=s.replace('往下收','降').replace('往上推','加').replace('辅助1返送现在有声没','辅助1有声没')
        if not s or len(s)>220:raise ValueError('请使用单条清晰口令')
        if re.search('如果|他说|假如|文稿|测试句|刚才说|原话|比如|好像|可能|有人说|口令是|还没|能不能|是不是|不要切到|别切到|先不切|还是|取消刚才的上条|算了|不确定|会怎样|不要执行',s):raise ValueError('转述、假设、否定或歧义，保持现状')
        if '不对' in s:
            if not re.fullmatch('切[^切]+不对切[^切]+',s):raise ValueError('改口范围不清，请重说')
            s=s.split('不对')[-1]
        if s.endswith('?') and not re.search('吗|多少|什么|谁|没|查',s):raise ValueError('疑问口气，不自动执行')
        s=s.rstrip('?')
        s=re.sub('([1-8])号me',r'me\1',s)
        s=re.sub('再(?=准备me|备me|上海|香港|辅助|切预监|上角标|主输出|打开|关掉|调低|把|给我|预监右窗)','然后',s)
        s=join_windows(s)
        segments=re.split('然后|接下来|紧接着|同时再|接着|最后再|然后再',s)
        for part in segments:simstep(part,st,a)
        if not a:raise ValueError('没有形成可执行计划')
        seen=set()
        for x in a:
            k=x['op']
            if k in ('audio.open','audio.mute','audio.delta','audio.set','bus.delta','bus.set','send.on','send.off','send.delta','video.take','video.mix','gfx.logo'):
                tag=('mix' if k in ('video.mix','video.take') else k.split('.')[0],x.get('target') if k not in ('video.take','video.mix') else '',x.get('bus',''))
                if tag in seen:raise ValueError('重复或冲突操作，请拆分确认')
                seen.add(tag)
        if any(x['op'].endswith(('status','query','read')) and x['op']!='audio.read' for x in a) and any(x['op'] in ('video.take','audio.open','audio.mute','video.mix','gfx.on') for x in a):raise ValueError('查询和播出混在一起，请拆分口令')
        if st['jobs'] and any(x['op']=='me.reserve' and x['target']==st['jobs'][0]['k'] for x in a) and state['jobs']:raise ValueError('请先撤销绑定旧布局的联动')
        return dict(ok=True,text=text,steps=a,reason='',state=st)
    except (ValueError,KeyError,IndexError) as e:
        return dict(ok=False,text=text,steps=[],reason=str(e),state=state)
class Agent:
    def __init__(self,profile='TC1'):
        self.st=new(profile);self.rev=0;self.last=None;self.pending=None;self.logs=[]
    def log(self,msg):
        self.logs=([time.strftime('%H:%M:%S')+'  '+msg]+self.logs)[:18]
    def tick(self,now):
        s=self.st
        if not s['jobs']:return
        j=s['jobs'][0];phase=j['phase']
        if phase=='等待入场':
            if now>=j['expires']:s['jobs']=[];self.log('入场等待超时');self.rev+=1;return
            if s['pgm']!=j['k']:return
            j.update(phase='等待上条',due=now+j['d'],generation=s['generation'])
        if j['generation']!=s['generation'] or s['pgm']!=j['k']:
            self.finish();return
        if j['phase']=='等待上条' and now>=j['due']:
            if '标题' in s['gfx'] or now-j['due']>.25:self.finish();return
            s['gfx']['标题']=j['title'];self.rev+=1
            if j['owner']=='clip':s['playing']=True;s['follow']=j['k'];s['mute'][j['k']]=False
            j.update(phase='显示中',due=now+j['h'] if j['h'] else None)
            self.log('触发 · '+j['title'])
        if j['phase']=='显示中' and j['due'] and now>=j['due']:self.finish()
    def finish(self):
        s=self.st
        if not s['jobs']:return
        j=s['jobs'].pop()
        if j['phase']=='显示中' and s['gfx'].get('标题')==j['title']:s['gfx'].pop('标题')
        if s['follow']:
            s['mute'][s['follow']]=True;s['follow']='';s['playing']=False
        self.rev+=1;self.log('联动结束，旧任务失效')
    def command(self,op,text='',token=''):
        now=time.monotonic();self.tick(now)
        if op=='reset':
            if text not in ('TC1','Mini Go','Mini X / 4K','2 Elite'):raise ValueError('配置不存在')
            cfg=self.st['program'];self.__init__(text);self.st['program']=cfg;self.log('重置 '+text)
        elif op=='stop':
            self.finish();self.rev+=1;self.pending=None;self.last=None;self.log('人工接管 · 已取消任务')
        elif op=='parse':
            r=compile_plan(text,self.st);st=r.pop('state')
            self.last=r;self.pending=None
            if r['ok']:
                self.pending=(secrets.token_hex(8),self.rev,st,now+45)
            else:self.log('拦截 · '+r['reason'])
        elif op=='commit':
            p=self.pending
            if not p or token!=p[0] or self.rev!=p[1] or now>=p[3]:raise ValueError('计划失效，请重新解析')
            if self.st['jobs'] and not p[2]['jobs']:
                old=self.st['jobs'][0]
                if old['phase']=='显示中':p[2]['gfx'].pop('标题',None)
                if self.st['follow']:p[2]['mute'][self.st['follow']]=True;p[2]['follow']='';p[2]['playing']=False
            self.st=p[2];self.rev+=1;self.pending=None
            for j in self.st['jobs']:j.setdefault('expires',now+60)
            self.log('模拟执行 · '+self.last['text']);self.tick(now)
        elif op=='take':
            if self.st['pvw']==self.st['pgm']:raise ValueError('预监与主输出相同')
            self.st['pgm'],self.st['pvw']=self.st['pvw'],self.st['pgm'];self.st['generation']+=1
            self.rev+=1;self.pending=None;self.log('手切 · '+nm(self.st['pgm']));self.tick(now)
        elif op!='view':raise ValueError('未知操作')
        if self.pending and (self.pending[1]!=self.rev or self.pending[3]<=now):self.pending=None
        return dict(state=self.st,plan=self.last,token=self.pending[0] if self.pending else '',logs=self.logs,now=now)
