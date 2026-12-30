"""TriCaster main DSK overlay helper (DSK1–4): select, take, scale, position.

Verified on TC2 Elite 8-1-230825 (HTTP API on 5952):
- main_dskN_select_named_input uses upper-case INPUT9 (state reads back input9)
- main_dskN_take true/false switches DSK N on/off (fade, ~2 s state change)
- Positioner shortcuts exist for main_dskN: _positioning_and_crop_enable,
  _keep_aspectratio, _scale_x/_scale_y (0.35 = 35%), _position_x/_position_y
  (relative to 540 px, same unit as M/E layers).  Position/scale have no
  shortcut_states readback; verify on the TC output/monitor.
"""
import re, time, unicodedata, urllib.parse
from signals import digits

PKG_SCALE=0.35
CORNERS={'右上角':'tr','左上角':'tl','右下角':'br','左下角':'bl','居中':'c'}

def _clean(text):
    s=unicodedata.normalize('NFKC',str(text)).lower()
    s=re.sub(r'(?<=\d)\.(?=\d)','§',s)
    s=re.sub(r'(?<=[0-9])\s*[,，]\s*(?=[-+]?[0-9])','÷',s)
    s=re.sub(r'[\s，,。.!！?？、；;：:]+','',s)
    s=s.replace('§','.').replace('÷',',')
    s=digits(s)
    s=re.sub(r'^(?:麻烦你|麻烦|请帮我|请|帮我|帮忙|给我)+','',s)
    return s

def _dsk_num(token):
    try:n=int(token)
    except Exception:return None
    return n if 1<=n<=4 else None

def _scale_from(pct):
    try:v=float(pct)/100.0
    except Exception:raise ValueError('缩放百分比无效')
    if not 0.05<=v<=2.0:raise ValueError('缩放百分比需在 5% 到 200% 之间')
    return round(v,4)

def parse(text,resolve=None,ctx=None,strict=True):
    """Parse a DSK command.  resolve(label)->source id (input9/ddr1/...).
    ctx may carry {'dsk': last_used_number} for follow-up steps such as
    「作为包装上到右上角」.  Returns dict or None."""
    s=_clean(text)
    ctx=ctx or {}
    suffix=r'(?:里面|里|中|上)?'
    # 组合口令：把X上到DSK1，放在右上角 / 把X作为DSK1的信号源放右上角
    combo=re.search(r'(?:[,，、]?(?:然后|再)?)?(?:把它|把包装|包装)?(?:放在|放到|放进|摆到|摆在|移到|移至|放)(?:画面)?的?(右上角|左上角|右下角|左下角|居中)$',s)
    if combo and re.search(r'ds[k]?[1-4]',s):
        base=s[:combo.start()]
        if base and not re.fullmatch(r'ds[k]?[1-4]',base):
            inner=parse(base,resolve,ctx,strict)
            if inner and inner.get('action')=='show':
                inner['corner']=CORNERS[combo[1]]
                inner['scale']=PKG_SCALE
                return inner
    # hide / take off（下掉/切掉/收掉/撤掉/关掉 等口语）
    HIDE=r'(?:关掉|关闭|关上|撤下|撤掉|下掉|切掉|收掉|切走|撤走|取消|关|撤|下)'
    m=re.fullmatch(r'(?:把|将)?(?:'+HIDE+r')?dsk?([1-4])(?:'+HIDE+r')?',s)
    if m and re.search(r'关|撤|取消|下|切掉|收掉|切走|撤走',s):return dict(action='hide',dsk=_dsk_num(m[1]))
    m=re.fullmatch(r'(?:把|将)?(?:'+HIDE+r')(?:dsk)?([1-4])',s)
    if m:return dict(action='hide',dsk=_dsk_num(m[1]))
    # scale: 把DSK1缩放到35% / DSK1大小百分之三十 / DSK1显示比例调到30%
    m=re.fullmatch(r'(?:把|将)?dsk?([1-4])(?:的)?(?:显示)?(?:大小|缩放|比例|画面|尺寸)?(?:调到|调成|调至|设为|设置为|改为|改成|缩放到|缩放为|缩放|放大到|缩小到|至|到|为)?(?:百分之)?([0-9.]+)%?(?:左右)?',s)
    if m and ('%' in s or '百分之' in text or '缩放' in s or '大小' in s or '比例' in s):
        pct=m[2]
        if '%' not in s and '百分之' not in text and float(pct)<=2: pct=float(pct)*100
        return dict(action='scale',dsk=_dsk_num(m[1]),scale=_scale_from(pct))
    # corner / position: DSK1放到右上角, 作为包装上到右上角, 把DSK1移到右上角
    m=re.fullmatch(r'(?:把|将)?(?:dsk?([1-4]))?(?:作为)?(?:包装|角标|画面|它|片子|小片)?(?:放在|放到|放进|放入|移到|移|摆到|摆在|放|调到|调至|上到|到|至|在|上)?(?:画面的?|屏幕的?)?(右上角|左上角|右下角|左下角|居中)',s)
    if m and ('角' in s or '居中' in s):
        n=_dsk_num(m[1]) if m[1] else ctx.get('dsk')
        if not n:
            if strict:raise ValueError('请说明是哪个 DSK，例如「DSK1 放到右上角」')
            return None
        return dict(action='corner',dsk=n,corner=CORNERS[m[2]],scale=PKG_SCALE)
    # explicit position: DSK1位置 x=1.0 y=-0.6 / DSK1坐标1.0,-0.6
    m=re.fullmatch(r'(?:把|将)?dsk?([1-4])(?:的)?(?:位置|坐标)(?:调到|设为|设置为|改为|移到|放到|到|至)?x?[=＝]?([-+]?[0-9.]+)[,，]?y?[=＝]?([-+]?[0-9.]+)',s)
    if m:
        return dict(action='position',dsk=_dsk_num(m[1]),x=float(m[2]),y=float(m[3]))
    # show source on DSK: 把X上到DSK1 / X放到DSK1里面 / 把X送进DSK1
    m=re.fullmatch(r'(?:把|将)?(.+?)(?:作为|上到|上至|放到|放进|放入|送到|送进|加进|加到|上|进到|接进|接入|切到|切进)dsk?([1-4])(?:的)?(?:信号源|信号|来源|输入源|画面源)?'+suffix,s)
    if not m:
        m=re.fullmatch(r'(?:把|将)?dsk?([1-4])(?:上到|切到|换到|换成|改成|设为|用|放|上)(.+)',s)
        if m:label,nt=m[2],m[1]
        else:label=None
    else:label,nt=m[1],m[2]
    if label:
        label=re.sub(r'^(?:把|将|请|帮我|给我)+','',label)
        label=re.sub(r'(?:画面|信号|这条|这个|的)$','',label).strip('的')
        if not label:return None
        if resolve is None:raise ValueError('没有信号解析器')
        try:src=resolve(label)
        except ValueError as e:raise ValueError(str(e)) from None
        return dict(action='show',dsk=_dsk_num(nt),source=src,label=label)
    return None

def _sc(dev,name,value):
    return dev.request('/v1/shortcut?'+urllib.parse.urlencode(dict(name=name,value=str(value))))

def _states(dev):
    from Director.tricaster import xml
    raw=dev.request('/v1/dictionary?key=shortcut_states')
    return {e.get('name'):e.get('value','').lower() for e in xml(raw).iter('shortcut_state')}

def _dsk(dev,n):
    m=dev.request('/v1/dictionary?key=shortcut_states')
    from Director.tricaster import xml
    st={e.get('name'):e.get('value','') for e in xml(m).iter('shortcut_state')}
    return st.get(f'main_dsk{n}_select_named_input',''),(st.get(f'main_dsk{n}_take','') or '').lower()

def _expected_name(src):
    if src.startswith('input'):return 'INPUT'+src[5:]
    if src.startswith('ddr'):return 'DDR '+src[3:]
    return src.upper()

def _wait(dev,fn,timeout=3.0,step=.12):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        if fn():return True
        time.sleep(step)
    return False

def _corner_xy(corner,scale,margin_x=30,margin_y=24):
    w,h=1920*scale,1080*scale
    if corner in ('tl','bl'):cx=margin_x+w/2
    elif corner in ('tr','br'):cx=1920-margin_x-w/2
    else:cx=960
    if corner in ('tl','tr'):cy=margin_y+h/2
    elif corner in ('bl','br'):cy=1080-margin_y-h/2
    else:cy=540
    return round((cx-960)/540,3),round((cy-540)/540,3)

def _apply_geometry(dev,n,scale=None,x=None,y=None,corner=None):
    _sc(dev,f'main_dsk{n}_positioning_and_crop_enable','true')
    _sc(dev,f'main_dsk{n}_keep_aspectratio','false')
    if corner:
        x,y=_corner_xy(corner,scale)
    if scale is not None:
        _sc(dev,f'main_dsk{n}_scale_x',f'{scale:.4f}')
        _sc(dev,f'main_dsk{n}_scale_y',f'{scale:.4f}')
    if x is not None:_sc(dev,f'main_dsk{n}_position_x',f'{x:.3f}')
    if y is not None:_sc(dev,f'main_dsk{n}_position_y',f'{y:.3f}')
    return x,y

def apply(tc,cmd,r=None):
    """Execute a parsed DSK command on the live device through Control.
    Requires rehearsal direct mode (tc.free), because DSK is on program output."""
    n=cmd['dsk']; act=cmd['action']
    if not getattr(tc,'free',False):
        raise ValueError('DSK 改动会影响主输出，请先开启「彩排直控」再操作')
    with tc.io:
        dev=tc.dev
        if not dev or not tc.ready():raise ValueError('请等待 TC2 稳定回读后再操作 DSK')
        if r is not None and (r.get('epoch'),r.get('rev'))!=(tc.epoch,tc.rev):raise ValueError('台面已变化，请重新发令')
        if act=='show':
            src=cmd['source']; name=_expected_name(src)
            _,before=_dsk(dev,n)
            was_on=before=='true'
            _sc(dev,f'main_dsk{n}_select_named_input',name)
            ok=_wait(dev,lambda: _dsk(dev,n)[0].lower()==src,timeout=2.0)
            if not ok:raise ValueError(f'DSK{n} 切换信号后回读不符（期望 {src}）')
            # TC 的 main_dskN_take 是切换动作而不是置位：已开启时再发一次会把它关掉
            if was_on:
                if not _wait(dev,lambda: _dsk(dev,n)[1]=='true',timeout=0.7):
                    _sc(dev,f'main_dsk{n}_take','true')
            else:
                _sc(dev,f'main_dsk{n}_take','true')
            on=_wait(dev,lambda: _dsk(dev,n)[1]=='true',timeout=3.5)
            if not on:raise ValueError(f'DSK{n} 已选 {src} 但切入未回读，请检查 TC 画面')
            msg=(f'DSK{n} ← {src.upper()} · 原已开启，切换信号并保持回读' if was_on
                 else f'DSK{n} ← {src.upper()} · 已切入并回读')
            if cmd.get('corner'):
                scale=cmd.get('scale') or PKG_SCALE
                var=_corner_xy(cmd['corner'],scale)
                _apply_geometry(dev,n,scale=scale,x=var[0],y=var[1])
                label={'tr':'右上角','tl':'左上角','br':'右下角','bl':'左下角','c':'居中'}[cmd['corner']]
                msg+=f' · 包装缩放 {round(scale*100,1)}% → {label}（已发送，位置/缩放以 TC 画面为准）'
            with tc.guard:
                tc.updated=time.monotonic();tc.invalidate();tc.log(msg)
            return msg
        if act=='hide':
            _,before=_dsk(dev,n)
            if before!='true':
                msg=f'DSK{n} 已是关闭状态，未重复发送'
                with tc.guard:
                    tc.updated=time.monotonic();tc.invalidate();tc.log(msg)
                return msg
            _sc(dev,f'main_dsk{n}_take','false')
            off=_wait(dev,lambda: _dsk(dev,n)[1]=='false',timeout=3.5)
            msg=f'DSK{n} 已关闭' if off else f'DSK{n} 已发送关闭，但回读未确认'
            with tc.guard:
                tc.updated=time.monotonic();tc.invalidate();tc.log(msg)
            return msg
        if act=='scale':
            _apply_geometry(dev,n,scale=cmd['scale'])
            msg=f'DSK{n} 缩放 {round(cmd["scale"]*100,1)}% · 已发送（位置/缩放无回读，以 TC 画面为准）'
        elif act=='corner':
            scale=cmd.get('scale') or PKG_SCALE
            var=_corner_xy(cmd['corner'],scale)
            _apply_geometry(dev,n,scale=scale,x=var[0],y=var[1],corner=None)
            label={'tr':'右上角','tl':'左上角','br':'右下角','bl':'左下角','c':'居中'}[cmd['corner']]
            msg=f'DSK{n} 包装缩放 {round(scale*100,1)}% → {label}（x={var[0]}, y={var[1]}）· 已发送，以 TC 画面为准'
        else:
            _apply_geometry(dev,n,x=cmd['x'],y=cmd['y'])
            msg=f'DSK{n} 位置 x={cmd["x"]} y={cmd["y"]} · 已发送，以 TC 画面为准'
        with tc.guard:
            tc.updated=time.monotonic();tc.invalidate();tc.log(msg)
            if hasattr(dev,'windows'):pass
        return msg
