import studio,re,unicodedata
import json,threading,csv,io,time,os,sys,secrets,webbrowser,base64,wave,urllib.request,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from agent import Agent,NAMES,PROFILES
import channel_plan as cp
rename=cp.Rename()
import qwen_api,logging,live,nlu,schedule,dsk,audio,media,transition
import program_info as pinfo
from agent import compile_plan,program_config,PROGRAM_PATH,PEOPLE,clean
import copy
stream=None
BASE=Path(__file__).resolve().parent
def rows(name):
    with (BASE/name).open(encoding='utf-8-sig') as f:return list(csv.reader(f))[1:]
tests=rows('results.csv')
cues=rows('rundown.csv')
controller=Agent()
sys.path.insert(0,str(BASE.parent))
from Director.app import Control
from Director.domain import parse as parse_tc,describe as describe_tc
tc=Control()
def poll_tc():
    n=0
    while True:
        if tc.dev:
            tc.poll(n%5==0)
            n+=1
        time.sleep(min(3, .3 * 2**min(tc.read_failures,4)))

from tc_names import names,resolve
from signals import DeviceSignals,show_context,sim_aliases
from Director.domain import sources
import tc_windows,tc_template
def poll_names():
    while True:
        d=tc.dev
        if d and tc.ready():names.sync(d)
        time.sleep(3)

from tc_roundtrip import rehearse
tc_gate=threading.Lock()
recent=[]
def device_context():
    with tc.guard:
        table,details,err=names.snapshot(tc.dev)
        catalog=DeviceSignals(table,sources,controller.st['program'])
        reg=studio.registry().get('templates',{})
        templates={name:dict(layers=len(str(tpl.get('layers',''))),inputs=list(tpl.get('inputs',[]))) for name,tpl in reg.items()}
        return dict(localRehearsal=studio.registry(),channelNames=table,signals=catalog.rows(),conflicts=catalog.conflicts,unresolved=catalog.unresolved,readback=details,
                    templates=templates,recent=list(recent[-4:]),
                    windows=dict(getattr(tc.dev,'windows',{})),pgm=tc.rows[0],pvw=tc.rows[1],
                    tally=tc.lights,ready=tc.ready(),syncError=err)

def tc_action(r):
    if r.get('op') in ('view','stop'):return tc_dispatch(r)
    if not tc_gate.acquire(False):raise ValueError('有动作正在核对，请稍候')
    try:
        if r.get('op')=='rehearse':
            steps=rehearse(tc,r)
            return dict(tc_dispatch(dict(op="view")),report=steps)
        return tc_dispatch(r)
    finally:tc_gate.release()


def parse_me_mode(text):
    """识别「ME1 切换到 Effect 模式 / ME1 切回 Mix 模式」。"""
    from signals import digits
    s=re.sub(r'\s+','',unicodedata.normalize('NFKC',text)).lower().replace('m/e','me').replace('艾美','me').replace('米易','me')
    s=digits(s)
    m=re.fullmatch(r'(?:请|帮我)?(?:把|将)?me([1-8])(?:的)?(?:模式)?(?:切换?到|切回|切到|进入|改为|改成|换成|设为|调成|调到|到|用)?(effect|效果|mix|混合)(?:模式|状态)?[。.]?',s)
    return ('v'+m[1],'effect' if m[2] in ('effect','效果') else 'mix') if m else None

def set_me_mode(tc,me,want,r):
    from tc_windows import snapshot
    with tc.io:
        dev=tc.dev
        if not dev or not tc.ready() or (r.get('epoch'),r.get('rev'))!=(tc.epoch,tc.rev):raise ValueError('台面变化，请重新发令')
        if not (tc.quick or tc.arm or tc.free):raise ValueError('请开启预监直送、授权或彩排直控后再切换 ME 模式')
        if not tc.free and (tc.rows[0]==me or tc.lights.get(me,[False,False])[0]):
            raise ValueError('ME'+me[1:]+' 正在播出，请开启彩排直控后再切换模式')
        dev.set_me_mode(me,want)
        for delay in (.15,.2,.2,.3,.3,.4,.4,.4):
            time.sleep(delay)
            values=snapshot(dev)[1]
            if values.get(me+'_toggle_mix_effect_mode')==('true' if want=='effect' else 'false'):
                with tc.guard:
                    tc.invalidate()
                    if hasattr(dev,'windows'):dev.windows.pop(me,None)
                    tc.log('ME'+me[1:]+(' 已切换到 Effect 模式' if want=='effect' else ' 已切换回 Mix 模式'))
                return 'ME'+me[1:]+(' · Effect 模式' if want=='effect' else ' · Mix 模式')+' · 已回读'
        raise ValueError('ME'+me[1:]+' 模式切换后回读不符，请核对真机')

def _dsk_resolver():
    with tc.guard:
        table=names.sync(tc.dev) if tc.dev else {}
        pvw=tc.rows[1]
    program=controller.st['program']
    def resolve_label(label):
        return DeviceSignals(table,sources,program).resolve(label)
    return resolve_label

def _signals_resolver(program=None):
    """带 labels 属性的信号解析器（供音频/播放器/转场模块复用）。"""
    with tc.guard:
        table = names.sync(tc.dev) if tc.dev else {}
        pvw = tc.rows[1]
    program = program or controller.st['program']
    cat = DeviceSignals(table, sources, program)
    # 节目总控别名（音频/播放器通道等）与彩排角色→输入通道映射
    try:
        for k, v in (pinfo.load().get('aliases') or {}).items():
            if k not in cat.conflicts and k not in cat.unresolved and v in table:
                cat.aliases.setdefault(k, v)
        for i, role in enumerate(studio.registry().get('roles') or []):
            ch = f'input{i + 1}'
            if role and ch in table and role not in cat.aliases and role not in cat.conflicts and role not in cat.unresolved:
                cat.aliases[role] = ch
    except Exception:
        pass

    def resolve_label(label):
        return cat.resolve(label)

    resolve_label.labels = list(cat.aliases.keys())
    resolve_label.catalog = cat
    return resolve_label


def _media_map():
    try:
        return pinfo.load().get('media', {})
    except Exception:
        return {}


def _plan_once(r,text):
    with tc.guard:
        dev=tc.dev
        if not dev or r.get('epoch')!=tc.epoch or r.get('rev')!=tc.rev:raise ValueError('台面已变化，请重新发令')
        tc.pending=None
        if not 1<=len(text)<=100:raise ValueError('请说单条口令')
        pvw=tc.rows[1]
    import re
    rename.pending=None
    change=cp.parse_rename(text,names.sync(dev)) if re.search('改名|命名|改叫|名字|长名|短名|改称',text) else None
    if change:
        ticket=rename.plan(tc,names,r,change)
        return dict(tc_dispatch(dict(op='view')),rename=ticket)
    me_mode=parse_me_mode(text)
    if me_mode:
        msg=set_me_mode(tc,me_mode[0],me_mode[1],r)
        return dict(tc_dispatch(dict(op='view')),hint=msg)
    program=controller.st['program']
    resolver=_signals_resolver(program)
    try:audio_cmd=audio.parse(text,resolver,{})
    except ValueError as e:raise ValueError(str(e)+'，未发送') from None
    if audio_cmd:
        hint=audio.apply(tc,audio_cmd,r)
        return dict(tc_dispatch(dict(op='view')),hint=hint)
    try:media_cmd=media.parse(text,resolver,{},_media_map())
    except ValueError as e:raise ValueError(str(e)+'，未发送') from None
    if media_cmd:
        hint=media.apply(tc,media_cmd,r)
        return dict(tc_dispatch(dict(op='view')),hint=hint)
    try:trans_cmd=transition.parse(text,resolver,{})
    except ValueError as e:raise ValueError(str(e)+'，未发送') from None
    if trans_cmd:
        hint=transition.apply(tc,trans_cmd,r)
        return dict(tc_dispatch(dict(op='view')),hint=hint)
    try:
        dsk_cmd=dsk.parse(text,_dsk_resolver(),{})
    except ValueError as e:
        raise ValueError(str(e)+'，未发送') from None
    if dsk_cmd:
        hint=dsk.apply(tc,dsk_cmd,r)
        return dict(tc_dispatch(dict(op='view')),hint=hint)
    try:
        layout=tc_windows.parse_layout(text,program['me'])
    except ValueError as e:
        raise ValueError(str(e)+'，未发送')
    if layout:
        hint=tc_windows.prepare(tc,r,(layout,{}),program['me'],program)
        return dict(tc_dispatch(dict(op='view')),hint='多视窗模板 · '+hint)
    try:
        parsed=tc_windows.parse_layers(text)
    except ValueError:
        registry=DeviceSignals(names.sync(dev),sources,program)
        parsed=tc_windows.parse_layers(text,registry)
    parsed=parsed or tc_windows.parse_windows(text)
    if parsed:
        hint=tc_windows.prepare(tc,r,parsed,program['me'],program)
        return dict(tc_dispatch(dict(op='view')),hint=hint)
    table=names.sync(dev)
    a,cam=resolve(text,table,pvw,program)
    with tc.guard:
        if program!=controller.st['program'] or dev!=tc.dev or tc.epoch!=r['epoch'] or tc.rev!=r['rev']:raise ValueError('台面已变化，请重新发令')
        free=bool(getattr(tc,'free',False));direct=False;cut=False;title=(cam+' → ' if cam else '')
        if a[0] in ('preview','take'):
            title=(cam+' → ' if cam else '')+a[1].upper()
            direct=a[0]=='preview' and r.get('direct') is True and (tc.quick or tc.arm or free)
            cut=a[0]=='take' and r.get('direct') is True and free
            if not direct and not cut and not tc.arm:
                return dict(tc_dispatch(dict(op='view')),hint='只读预演 · '+('预监 ' if a[0]=='preview' else '切出 ')+title+' · 未发送')
            if not direct and not cut:
                r=dict(r,text=(a[1]+'准备' if a[0]=='preview' else '切'+a[1]))
    if direct:
        changed=tc.preview_now(a[1],r['epoch'],r['rev'])
        return dict(tc_dispatch(dict(op='view')),hint=title+(' · 已送预监，PGM 未变' if changed else ' · 已在预监，未重复发送'))
    if cut:
        staged=tc.cut_now(a[1],r['epoch'],r['rev'])
        return dict(tc_dispatch(dict(op='view')),hint='彩排直控 · '+title+' · 已直接切出并回读'+(' · 先预监后切出' if staged else ''))
    with tc.guard:
        if not tc.dev or r.get('epoch')!=tc.epoch:raise ValueError('设备会话已变化')
    tc.action(r)
    return tc_dispatch(dict(op='view'))


def _plan_miss(exc):
    return any(x in str(exc) for x in ('未匹配支持','未同步或未登记','无法唯一匹配','信号不唯一','请明确单路'))

def _needs_free_step(text):
    resolver=_signals_resolver()
    for mod,args in ((audio,()),(media,({},_media_map())),(transition,())):
        try:
            cmd=mod.parse(text,resolver,*args)
        except ValueError:
            return True
        if cmd and cmd.get('action')!='query':
            return True
    return False

def _step_support(text):
    program=controller.st['program']
    try:
        resolver=_signals_resolver(program)
        if audio.parse(text,resolver,{}):return True,''
        if media.parse(text,resolver,{},_media_map()):return True,''
        if transition.parse(text,resolver,{}):return True,''
    except ValueError as e:return False,str(e)
    try:
        if tc_windows.parse_layout(text,program['me']):return True,''
    except ValueError as e:return False,str(e)
    try:
        reg=None
        try:
            with tc.guard:d=tc.dev
            if d:reg=DeviceSignals(names.sync(d),sources,program)
        except Exception:reg=None
        try:pl=tc_windows.parse_layers(text)
        except ValueError:pl=None
        if not pl and reg is not None:pl=tc_windows.parse_layers(text,reg)
        if not pl:
            try:pl=tc_windows.parse_windows(text)
            except ValueError as e:
                if '双窗请指定' in str(e):return False,'窗位不完整'
        if pl:return True,''
    except ValueError as e:return False,str(e)
    try:
        with tc.guard:
            d=tc.dev;table=names.sync(d) if d else {};pvw=tc.rows[1]
        resolve(text,table,pvw,program)
        return True,''
    except ValueError as e:return False,str(e)

CORNER_CN={'tr':'右上角','tl':'左上角','br':'右下角','bl':'左下角','c':'居中'}
def _canon_steps(steps):
    bad=[];ctx={'dsk':None};resolver=_dsk_resolver();has_dsk=False;canon=[]
    for step in steps:
        try:
            cmd=dsk.parse(step,resolver,ctx,strict=False)
        except ValueError as e:
            bad.append((step,str(e)));continue
        if cmd:
            has_dsk=True
            if cmd.get('dsk'):ctx['dsk']=cmd['dsk']
            n=cmd['dsk']
            if cmd['action']=='show':canon.append(f"{cmd['source']}上到DSK{n}")
            elif cmd['action']=='hide':canon.append(f"关闭DSK{n}")
            elif cmd['action']=='scale':canon.append(f"DSK{n}缩放到{round(cmd['scale']*100,1)}%")
            elif cmd['action']=='corner':canon.append(f"DSK{n}放到{CORNER_CN[cmd['corner']]}")
            else:canon.append(f"DSK{n}位置x={cmd['x']}y={cmd['y']}")
            continue
        ok,why=_step_support(step)
        if not ok:bad.append((step,why))
        else:
            canon.append(step)
            if not has_dsk and _needs_free_step(step):has_dsk=True
    return bad,canon,has_dsk

def _handle_scheduled(text,r):
    info=schedule.parse(text)
    if not info:return None
    program=controller.st['program']
    with tc.guard:
        table=names.sync(tc.dev) if tc.dev else {};pvw=tc.rows[1]
    try:
        act,shown=resolve('切'+info['trigger'],table,pvw,program)
        target=act[1]
        if not re.fullmatch(r'input\d+|ddr[1-4]|v[1-8]',target):raise ValueError('触发目标必须是输入、播放器或 ME')
    except ValueError as e:
        raise ValueError('已识别为延时联动，但触发信号「'+info['trigger']+'」无法确认：'+str(e)) from None
    bad,canon,has_dsk=_canon_steps(info['steps'])
    if bad:
        detail='；'.join('「'+s+'」— '+w for s,w in bad)
        raise ValueError('已理解为延时联动：切到「'+info['trigger']+'」('+target.upper()+') 后 '+str(info['delay'])+' 秒，依次执行：'
                         +'；'.join(info['steps'])+'。其中 '+detail+'。未登记执行；请先确认素材/位置预设或改用已支持的步骤。')
    if not (tc.quick or tc.arm or getattr(tc,'free',False)):
        raise ValueError('请先开启预监直送或彩排直控，再登记联动计划')
    if has_dsk and not getattr(tc,'free',False):
        raise ValueError('该联动包含会影响主输出的操作（DSK/音频/播放器/转场），请先开启「彩排直控」再登记')
    job=schedule.add(target,target,info['delay'],info['steps'],trigger_name=info['trigger'],exec_steps=canon)
    hint=('已登记联动 #'+str(job['id'])+'：切到 '+info['trigger']+'('+target.upper()+') 后 '+str(info['delay'])+' 秒执行 '
          +'；'.join(info['steps'])+'（每步仍按当前权限与回读校验）')
    return dict(tc_dispatch(dict(op='view')),hint=hint,schedule=schedule.view())

def _handle_timer(text,r):
    info=schedule.parse_timer(text)
    if not info:return None
    bad,canon,has_dsk=_canon_steps(info['steps'])
    if bad:
        detail='；'.join('「'+s+'」— '+w for s,w in bad)
        raise ValueError('已理解为延时任务：'+str(info['delay'])+' 秒后执行 '+'；'.join(info['steps'])
                         +'。其中 '+detail+'。未登记执行。')
    if not (tc.quick or tc.arm or getattr(tc,'free',False)):
        raise ValueError('请先开启预监直送或彩排直控，再登记延时任务')
    if has_dsk and not getattr(tc,'free',False):
        raise ValueError('该延时任务包含会影响主输出的操作（DSK/音频/播放器/转场），请先开启「彩排直控」再登记')
    job=schedule.add('','',info['delay'],info['steps'],trigger_name='延时',exec_steps=canon,timer=True)
    hint=('已登记延时任务 #'+str(job['id'])+'：'+str(info['delay'])+' 秒后执行 '
          +'；'.join(info['steps'])+'（每步仍按当前权限与回读校验）')
    return dict(tc_dispatch(dict(op='view')),hint=hint,schedule=schedule.view())

def handle_plan(r):
    text=r['text']
    recent.append(text)
    del recent[:-8]
    if re.fullmatch(r'(?:取消|清空|撤销|停止)(?:所有|全部)?(?:联动|预约|计划|定时)(?:任务|口令)?[。.]?',text.strip()):
        n=schedule.clear()
        return dict(tc_dispatch(dict(op='view')),hint='已取消 '+str(n)+' 个联动计划',schedule=schedule.view())
    if '秒' in text and re.search(r'(?:之后|以后|过后|后)',text):
        cached=schedule.parse(text)
        if cached:
            return _handle_scheduled(text,r)
        if schedule.parse_timer(text):
            return _handle_timer(text,r)
    try:
        return _plan_once(r,text)
    except ValueError as first:
        if not _plan_miss(first):raise
        ctx={}
        try:ctx=device_context()
        except Exception:pass
        # 结构化本地安全校验放在 _plan_once 重放中；这里只负责把口语改写成一条标准口令
        cmd=nlu.suggest_correction(text,ctx,key,region,budget=r.get('budget',1800),miss=True)
        if not cmd:raise
        try:
            out=_plan_once(dict(r,text=cmd),cmd)
        except ValueError as second:
            raise ValueError(str(first)+' · 智能理解为「'+cmd+'」仍未通过：'+str(second)) from None
        hint=('智能理解为「'+cmd+'」 · '+(out.get('hint') or '')).strip(' ·')
        out['hint']=hint
        out['nlu']=dict(text=text,cmd=cmd)
        return out

def tc_dispatch(r):
    op=r.get('op')
    if op=='view':
        with tc.guard:
            table,error=names.view(tc.dev)
            return dict(tc.view(),camMap=table,catalog=device_context() if tc.dev else None,syncError=error,quick=tc.quick,failures=tc.read_failures,windows=dict(getattr(tc.dev,"windows",{})),schedule=schedule.view())
    if op=='testSignal':
        return dict(tc_dispatch(dict(op='view')),routing=studio.patch(tc,r))
    if op=='testDiscover':
        if not tc.dev:raise ValueError('请连接 TC2')
        return dict(tc_dispatch(dict(op='view')),discovered=list(studio.discovered(tc.dev)))
    if op=='renameApply':
        applied=rename.apply(tc,names,r)
        return dict(tc_dispatch(dict(op='view')),renamed=applied)
    if op=='free':
        if not tc.dev:raise ValueError('请先连接 TC2')
        tc.action(dict(op='free',on=bool(r.get('on'))))
        return dict(tc_dispatch(dict(op='view')),hint='彩排直控'+('已开启 · 明确口令直接执行，不再逐条确认' if tc.free else '已关闭 · 恢复演出保护'))
    if op=='meMode':
        if not tc.dev:raise ValueError('请先连接 TC2')
        msg=set_me_mode(tc,r.get('me',''),r.get('mode',''),r)
        return dict(tc_dispatch(dict(op='view')),hint=msg)
    if op=='template':
        if not tc.dev:raise ValueError('请先连接 TC2')
        if not tc.ready():raise ValueError('等待两次稳定回读后再写入 ME 模板')
        if not (tc.quick or tc.arm or getattr(tc,'free',False)):raise ValueError('请先开启预监直送或彩排直控，再写入 ME 模板')
        with tc.io:
            dev=tc.dev
            res=tc_template.apply_all(dev,r.get('mes') or ('ME1','ME2','ME3'))
            with tc.guard:
                if dev!=tc.dev:raise ValueError('连接已变化，模板写入结果请核对真机')
                tc.invalidate()
                if hasattr(dev,'windows'):dev.windows.clear()
                tc.log('ME1–3 多窗模板已写入，模式与层信号已回读')
        return dict(tc_dispatch(dict(op='view')),hint='ME1–3 多窗模板已写入 · 模式/层信号已回读 · 位置缩放请核对真机画面',template=res)
    if op=='resumePreview':
        with tc.guard:
            tc.tick()
            if (not tc.dev or tc.busy or tc.arm or not tc.ready() or tc.epoch!=r.get('epoch')
                or tc.rev!=r.get('rev') or r.get('host')!=tc.dev.host
                or tc.dev.port!=int(os.getenv('LAB_TC2_PORT','5952')) or os.getenv('LAB_TC2')!=tc.dev.host):
                raise ValueError('请核对 TC2 地址，等待两次稳定回读')
            tc.stop()
            tc.quick=True
            tc.log('已恢复预监直送 · 不重放旧口令')
        return tc_dispatch(dict(op='view'))
    if op=='windows':
        tc_windows.register(tc,r)
        return tc_dispatch(dict(op='view'))
    if op=='sync' and tc.dev:
        names.sync(tc.dev)
        return tc_dispatch(dict(op='view'))
    if op=='plan':
        return handle_plan(r)
    if op not in ('connect','sim','arm','stop','plan','cancel','confirm','free','meMode','template'):
        raise ValueError('无效的设备请求')
    if op=='arm' and r.get('scope') not in ('pvw','both'):raise ValueError('请选择权限')
    if op in ('plan','confirm','arm'):
        with tc.guard:
            if not tc.dev or r.get('epoch')!=tc.epoch:raise ValueError('设备会话已变化')
    tc.action(r)
    return tc_dispatch(dict(op='view'))

lock=threading.RLock()
speech=threading.Lock()
secret=secrets.token_urlsafe(32)
key=os.getenv('DASHSCOPE_API_KEY','')
region='intl' if os.getenv('TC_REGION')=='intl' else 'cn'
revision=0
def config_state():
    return dict(qwen=bool(key),region=region,revision=revision,asrModel=live.MODEL,layerControl=True)
def asr_context():
    """整段复核 ASR 上下文：由节目单一数据源（program_info + TC 信号名 + 测试素材）动态生成。"""
    info=pinfo.load()
    try:
        with tc.guard:
            table=names.snapshot(tc.dev)[0] if tc.dev else {}
    except Exception:
        table={}
    return pinfo.context_text(info, table)


def console_data():
    """节目总控页数据：节目信息 + 设备实时状态 + 音频/包装/播放器/转场 + 热词。"""
    view=tc_dispatch(dict(op='view'))
    info=pinfo.load()
    with tc.guard:
        table=names.snapshot(tc.dev)[0] if tc.dev else {}
    rows,words=pinfo.build_hotwords(info, table)
    states={}
    with tc.io:
        dev=tc.dev
        if dev and tc.ready():
            try:states=audio._states(dev)
            except Exception:states={}
    def name_of(ch):
        fields=table.get(ch) or {}
        return (fields.get('long_name') or fields.get('short_name') or fields.get('name') or ch).strip()
    audio_rows=[]
    for i in range(1,17):
        ch=f'input{i}'
        audio_rows.append(dict(id=ch,kind='input',label=name_of(ch),say=name_of(ch) if not re.fullmatch(r'INPUT \d+',name_of(ch),re.I) else f'输入{i}',
                               volume=states.get(ch+'_volume'),mute=states.get(ch+'_mute')=='true',solo=states.get(ch+'_solo')=='true'))
    aux_rows=[dict(id=f'aux{i}',kind='aux',label=f'辅助{i}',say=f'辅助{i}',volume=states.get(f'aux{i}_volume'),
                   mute=states.get(f'aux{i}_mute')=='true',solo=states.get(f'aux{i}_solo')=='true') for i in range(1,5)]
    master_row=dict(id='master',kind='master',label='主输出',say='主输出',volume=states.get('master_volume'),
                    mute=states.get('master_mute')=='true',solo=states.get('master_solo')=='true')
    dsk=[]
    for n in range(1,5):
        src=states.get(f'main_dsk{n}_select_named_input','')
        dsk.append(dict(n=n,source=src,on=states.get(f'main_dsk{n}_take')=='true',label=(table.get(src.lower(),{}) if src else {}).get('long_name',src)))
    players=[]
    for p in ('ddr1','ddr2','ddr3','ddr4','gfx1','gfx2'):
        players.append(dict(id=p,label=p.upper(),playing=states.get(p+'_play')=='true',stop=states.get(p+'_stop')=='true',
                            loop=states.get(p+'_loop_mode_toggle')=='true',autoplay=states.get(p+'_autoplay_mode_toggle')=='true',
                            entries=(info.get('media') or {}).get(p,[])))
    trans=dict(fade=states.get('main_background_select_fade')=='true',nonfade=states.get('main_background_select_saved_nonfade_transition')=='true',
               ftb=states.get('main_ftb_take')=='true',auto=states.get('main_auto')=='true')
    return dict(view=view,info=info,names=table,hot=rows,hotCount=len(words),audio=dict(inputs=audio_rows,aux=aux_rows,master=master_row),
                dsk=dsk,players=players,trans=trans,generated=pinfo.manifest(),ts=time.time())

def qwen(raw,key,region):
    if not key:raise ValueError('没有配置千问密钥')
    f=io.BytesIO()
    with wave.open(f,'wb') as w:
        w.setparams((1,2,16000,0,'NONE',''))
        w.writeframes(raw)
    uri='data:audio/wav;base64,'+base64.b64encode(f.getvalue()).decode()
    user=dict(role='user',content=[dict(type='input_audio',input_audio=dict(data=uri))])
    ctx=asr_context()
    attempts=[
        [dict(role='system',content=[dict(type='text',text=ctx)]),user],
        [dict(role='system',content=ctx),user],
        [user]]
    last=None
    for messages in attempts:
        payload=dict(model='qwen3-asr-flash',stream=False,asr_options=dict(language='zh',enable_itn=False),messages=messages)
        try:return qwen_api.completion(payload,key,region,15)
        except ValueError as e:
            last=e
            if 'HTTP 400' not in str(e):raise
    raise last
def network_status():
    import socket,urllib.parse
    proxy=urllib.request.getproxies().get('https','')
    if not proxy:return 'default'
    u=urllib.parse.urlsplit(proxy)
    if u.hostname not in ('localhost','127.0.0.1','::1') or not u.port:return 'default'
    try:
        with socket.create_connection((u.hostname,u.port),timeout=.35):return 'local'
    except OSError:return 'stale'

def tick():
    while True:
        tc.tick()
        with lock:controller.tick(time.monotonic())
        try:
            schedule.tick(tc.rows[0] if tc.dev else None,time.monotonic(),run_scheduled)
        except Exception:
            pass
        time.sleep(.025)
def run_scheduled(step):
    for attempt in range(20):
        with tc.guard:epoch,rev=tc.epoch,tc.rev
        try:
            out=tc_action(dict(op='plan',text=step,direct=True,epoch=epoch,rev=rev,budget=1800))
            break
        except ValueError as e:
            if '正在核对' in str(e) and attempt<19:
                time.sleep(.25);continue
            raise
    hint=(out.get('hint') or '').strip()
    if not hint or '未发送' in hint or '只读预演' in hint:
        raise ValueError(hint or '步骤未执行')
    return hint
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def out(self,d,code=200):
        html=isinstance(d,str)
        v=d.encode() if html else json.dumps(d,ensure_ascii=False).encode()
        self.send_response(code);self.send_header('Content-Length',str(len(v)))
        self.send_header('Content-Type',('text/html' if html else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src blob:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers();self.wfile.write(v)
    def host(self):return self.headers.get('Host')=='127.0.0.1:'+str(self.server.server_port)
    def do_GET(self):
        if not self.host():return self.out({},403)
        if self.path=='/ping':return self.out({'app':'director-lab-2','voice':'console1','console':True,'tc2':bool(os.getenv('LAB_TC2')),'tc2Host':os.getenv('LAB_TC2',''),'tc2Port':int(os.getenv('LAB_TC2_PORT','5952')),'network':network_status()})
        route=self.path.split('?')[0]
        if route=='/console':
            return self.out((BASE/'console.html').read_text('utf8').replace('SESSION_TOKEN',secret))
        if route=='/console/data':
            try:return self.out(console_data())
            except Exception as e:return self.out({'error':str(e)[:150]},400)
        if re.fullmatch('/rehearsal/(?:ME[123]|TX(?:0[1-9]|1[012]))[.]png',self.path.split('?')[0]):
            data=(BASE/self.path.split('?')[0][1:]).read_bytes()
            self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data);return
        if self.path!='/':return self.out({},404)
        self.out((BASE/'lab.html').read_text('utf8').replace('SESSION_TOKEN',secret))
    def do_POST(self):
        global key,region,revision,stream
        if not self.host() or self.headers.get('Origin')!='http://'+self.headers['Host'] or self.headers.get('X-Lab')!=secret:return self.out({},403)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<=n<=960000:raise ValueError('录音最长 30 秒')
            raw=self.rfile.read(n)
            if self.path=='/studio':
                return self.out(studio.render(json.loads(raw)['text']))
            if self.path=='/console/info':
                req=json.loads(raw)
                info=pinfo.save(req.get('info') or {})
                with tc.guard:
                    table=names.snapshot(tc.dev)[0] if tc.dev else {}
                rows,words=pinfo.build_hotwords(info,table)
                return self.out(dict(info=info,hot=rows,hotCount=len(words)))
            if self.path=='/tc':return self.out(tc_action(json.loads(raw)))
            if self.path=='/config':
                try:
                    cfg=json.loads(raw)
                    action=cfg.get('action')
                    if action not in ('replace','clear'):raise ValueError()
                except Exception:return self.out({'error':'请刷新页面后重试'},400)
                with speech:
                    if cfg.get('revision')!=revision:raise ValueError('其他页面已更新配置，请刷新')
                    if action=='clear':
                        key=''
                    else:
                        value=cfg.get('key','')
                        zone=cfg.get('region')
                        if zone not in ('cn','intl'):raise ValueError('请检查地域')
                        if not isinstance(value,str) or not value.strip() or len(value)>2048 or not value.isprintable() or not value.isascii() or " " in value.strip():
                            raise ValueError('请填写有效的 API Key')
                        key,region=value.strip(),zone
                    if stream:stream.end.set();stream=None
                    revision+=1
                    return self.out(config_state())
            if self.path=='/listen':
                with speech:
                    if not key:raise ValueError('请填写密钥')
                    if stream:stream.end.set()
                    if network_status()=='stale':raise ValueError('本机代理已失效，请从访达双击启动语音导播.command，使用新页面')
                    stream=live.Live(key,region)
                    return self.out(dict(id=stream.id))
            if self.path.startswith('/pcm/'):
                x=stream
                if not x or self.path.split('/')[-1]!=x.id:raise ValueError('本次听写已取消')
                if len(raw)>32000:raise ValueError('音频分块过长')
                if not x.end.is_set():x.q.put_nowait(raw or None)
                if not raw and not x.end.wait(4.6):
                    x.end.set()
                    raise ValueError('实时识别超时，请重说')
                if x.error:raise ValueError(x.error)
                return self.out(dict(text=x.final+x.partial if raw else x.final,model=x.model))
            if self.path=='/rename-preview':
                change=cp.parse_rename(json.loads(raw)['text'])
                if not change:raise ValueError('改名口令不完整')
                return self.out(dict(channel=change[0],field=change[1],value=change[2]))
            if self.path=='/program':
                req=json.loads(raw)
                with tc_gate,lock:
                    old=controller.st['program']
                    if req.get('previous')!=old:raise ValueError('节目信息已更新，请刷新')
                    if 'load' in req:
                        if req['load'] not in PROFILES:raise ValueError('节目不存在')
                        cfg=PROFILES[req['load']]
                    else:
                        cfg=program_config(req['program'])
                        if cfg['title']!=old['title'] and cfg['title'] in PROFILES:raise ValueError('已有同名节目，请先加载')
                    profiles={**PROFILES,cfg['title']:cfg}
                    cp.store(PROGRAM_PATH,profiles,cfg['title'])
                    PROFILES.update(profiles)
                    with tc.guard:
                        rename.pending=None
                        tc.invalidate()
                        if tc.dev and old['title']!=cfg['title']:
                            tc.stop()
                            if hasattr(tc.dev,'windows'):tc.dev.windows.clear()
                    if old['title']!=cfg['title']:
                        generation=controller.rev
                        controller.__init__(controller.st['profile'])
                        controller.rev=generation
                    controller.st['program']=cfg
                    controller.pending=controller.last=None
                    controller.rev+=1
                    controller.log('已加载 '+cfg['title']+'，未写入设备名称')
                return self.out(dict(program=cfg,profiles=list(PROFILES)))
            if self.path=='/tc-hint':
                req=json.loads(raw)
                with tc.guard:
                    if not tc.dev or req.get('epoch')!=tc.epoch or req.get('rev')!=tc.rev or not tc.ready():
                        raise ValueError('台面已变化，请重新发令')
                    before=device_context()
                with lock:
                    version=controller.rev
                    context=show_context(controller.st,cues[controller.st['cue']-1],before)
                idea=live.device_hint(req['text'],context,key,region)
                if not idea:return self.out(dict(text=''))
                with tc.guard:
                    if req['epoch']!=tc.epoch or req['rev']!=tc.rev or version!=controller.rev or before!=device_context():
                        raise ValueError('台面或信号已变化，建议作废')
                # Suggestions never enter tc_action. A new, explicit request repeats all device checks.
                if '双窗' in idea:tc_windows.parse_windows(idea)
                elif resolve(idea,{},before['pvw'])[0][0]!='preview':raise ValueError('建议不是预监')
                return self.out(dict(text=idea))
            if self.path=='/suggest':
                original=json.loads(raw)['text']
                with lock:
                    st=copy.deepcopy(controller.st)
                    version=controller.rev
                plan=compile_plan(original,st)
                if plan['ok'] or not plan['reason'].startswith(('没把握','请明确窗位','信号不唯一')):return self.out(dict(text=''))
                try:
                    if '双窗' in clean(original):
                        idea=live.window_hint(original,st,cues[st['cue']-1],key,region)
                    elif plan['reason'].startswith('没把握'):
                        idea=live.suggest(original,key,region,show_context(st,cues[st['cue']-1]))
                    else:idea=''
                except Exception:raise ValueError('小模型不可用或超时，请核对信号表')
                with lock:
                    if version!=controller.rev:raise ValueError('台面已变化，请重新解析')
                    if idea and not compile_plan(idea,controller.st)['ok']:idea=''
                return self.out(dict(text=idea))
            if self.path=='/qwen':
                if len(raw)<8000 or len(raw)%2:raise ValueError('录音过短，请重试')
                if not speech.acquire(False):raise ValueError('正在处理上一条录音')
                try:
                    t=time.monotonic()
                    if not key:raise ValueError('请先填写百炼 API Key')
                    text=qwen(raw,key,region)
                    return self.out({'text':text,'ms':round((time.monotonic()-t)*1000)})
                finally:speech.release()
            if self.path=='/init':return self.out(dict(tcEnabled=True,channels=cp.CHANNELS,profiles=list(PROFILES),names=NAMES,people=PEOPLE,routeOptions=[f"cam{i}" for i in range(1,45)]+[k for k in sources if not k.startswith("v")],signalWords=sim_aliases({'aliases':{}}),titles=show_context(controller.st,[])["包装计划"]["标题"],program=controller.st["program"],cues=cues,cases=[r[:3] for r in tests],**config_state(),passed=sum(r[5]=='通过' for r in tests)))
            if self.path!='/agent':return self.out({},404)
            b=json.loads(raw)
            with lock:
                t=time.perf_counter()
                v=controller.command(b.get('op','view'),b.get('text',''),b.get('token',''))
                v.update(**config_state(),status='千问实时听写',ready=bool(key),ms=round((time.perf_counter()-t)*1000,2))
                self.out(v)
        except Exception as e:self.out({'error':str(e)[:150]},400)
if __name__=='__main__':
    logging.basicConfig(filename=BASE/'service.log',level=logging.INFO,format='%(asctime)s %(message)s')
    logging.info('start pid=%s',os.getpid())
    port=int(os.getenv('LAB_PORT','18774'))
    url='http://127.0.0.1:'+str(port)+'/'
    try:http=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    except OSError:
        with urllib.request.urlopen(url+'ping',timeout=2) as r:
            if json.load(r).get('app')!='director-lab-2':raise
        webbrowser.open(url);sys.exit()
    if os.getenv('LAB_TC2'):
        tc.action(dict(op='connect',host=os.getenv('LAB_TC2'),port=int(os.getenv('LAB_TC2_PORT','5952'))))
        tc.quick=True
    threading.Thread(target=poll_names,daemon=True).start()
    threading.Thread(target=poll_tc,daemon=True).start()
    threading.Thread(target=tick,daemon=True).start()
    print('Director Lab · '+url,flush=True)
    if not os.getenv('LAB_HEADLESS'):webbrowser.open(url)
    try:http.serve_forever()
    except KeyboardInterrupt:pass
    finally:logging.info('server stopped')
