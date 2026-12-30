"""TC2 two-box preparation. Each binding belongs to one connected device."""
import re,time
from agent import clean,join_windows
from tc_names import labels, NUM
from signals import DeviceSignals,digits
from Director.tricaster import xml
from Director.domain import sources

# A physical row assignment has no screen-position or main-bus semantics.
ROW_PREFIX=r'(?:(?:me([1-8]))的?)?([abcd])(?:通道|层|路|排|行)?(?:改成|改为|换成|换为|换|改|设置为|设为|给到|接入|接|用|给|选|放|切到|选择)?'
ROW=re.compile(ROW_PREFIX+r'((?:ddr|input|输入|播放器|摄像机|camera|cam)[0-9]{1,2}|[0-9]{1,2}号?机)')

def parse_layers(text,registry=None):
    import unicodedata
    s=unicodedata.normalize('NFKC',text).lower().strip()
    s=re.sub(r'\s+','',s).replace('m/e','me').replace('艾美','me')
    s=re.sub(r'^(?:发送指令[-:—]*|请|帮我|请帮我)?(?:把|将)?','',s)
    s=re.sub(r'^(?:准备|预备)[,、:]?(?=me)', '', s)
    s=re.sub(r'^(me[1-8一二三四五六七八])(?:准备|预备)[,、:]?',r'\1',s)
    if not re.match(r'me[0-9一二三四五六七八](?:的)?[,、:]?[abcd]',s):return None
    s=s.rstrip('。.!')
    s=digits(s)
    s=re.sub(r'^me([1-8])[:,、]',r'me\1',s)
    s=re.sub(r'([1-4])号播放[器机]',r'ddr\1',s).replace('播放机','播放器')
    row_pattern=ROW
    if registry:
        labels=[x for x,k in registry.aliases.items() if not k.startswith('v')]
        pattern='|'.join(map(re.escape,sorted(labels,key=len,reverse=True)))
        row_pattern=re.compile(ROW_PREFIX+'('+pattern+')')
    pos=0
    rows={}
    me=None
    while pos<len(s):
        match=row_pattern.match(s,pos)
        if not match:raise ValueError('请完整说出 ME、通道和信号，不能夹带切出或其他操作')
        number,row,word=match.groups()
        if not me:me=number
        if not me or (number and number!=me):raise ValueError('一次只能修改同一个 ME')
        if row in rows:raise ValueError('同一层重复指定，整句未发送')
        rows[row]=word
        pos=match.end()
        if pos==len(s):break
        sep=re.match(r'[,、;。.]?(?:然后再|然后|同时|并且|并|再|和)?(?:把|将)?',s[pos:])
        pos+=sep.end()
        if pos==len(s):raise ValueError('指令未说完')
    return 'v'+me,rows

LAYOUT_COUNT={'二':2,'两':2,'2':2,'三':3,'3':3,'四':4,'4':4}
LAYOUT_ME={'一':'1','二':'2','三':'3','四':'4','五':'5','六':'6','七':'7','八':'8'}

def parse_layout(text,preferred=None):
    """只含窗数的口令（如「三视窗准备」「准备三视窗」「ME2三视窗准备」）→ 对应模板的 ME。

    窗数是模板层数，不是 ME 编号：三视窗固定对应 3 层模板（当前 ME2），
    绝不把「三视窗」当成 ME3。没有对应层数模板时明确拒绝。"""
    import unicodedata
    raw=re.sub(r'[\s，,。.!！?？、；;：:]+','',unicodedata.normalize('NFKC',text)).lower()
    m=re.fullmatch(r'(?:好(?:的)?|嗯|呃|啊|那)?(?:请|帮我)?(?:准备|预备|预监|把|将)?(?:me([1-8一二三四五六七八])(?:的)?)?([二两2三3四4])(?:视窗|窗|框)(?:准备|预备|预监|模板)?(?:好|一下|好的)?[。.]?',raw)
    if not m:return None
    count=LAYOUT_COUNT[m[2]]
    if count not in (3,4):return None
    explicit='v'+LAYOUT_ME.get(m[1],m[1]) if m[1] else None
    if explicit:return explicit
    try:
        import studio
        templates=studio.registry().get('templates',{})
    except Exception:
        templates={}
    found=['v'+name[2:] for name,tpl in templates.items() if len(str(tpl.get('layers','')))==count]
    if len(found)==1:return found[0]
    if not found:raise ValueError(str(count)+' 视窗模板尚未建立，请先创建对应 ME 多窗模板')
    if preferred and 'v'+preferred[1:] in found:return 'v'+preferred[1:]
    raise ValueError('有多个 '+str(count)+' 视窗模板（'+' / '.join('ME'+k[1:] for k in sorted(found))+'），请说明 ME 编号')

def parse_windows(text):
    text=digits(text)
    s=clean(text).rstrip('.')
    # 真实口语常用「好，准备…」开头；去掉语气词与起手词，避免整句被拒
    s=re.sub(r'^(?:好的?|嗯|呃|啊|额|行|可以|那(?:么)?|来|开始|继续|请|帮我)+','',s)
    if not ('双窗' in s or ('me' in s and re.search('[左右]',s)) or re.match('[左右]',s)):return None
    if re.search(r'不|别|停|取消|没|如果|假如|他说|说错|还是|吗|呢|[?？]|切|上屏|然后再上|等待|秒后',s):
        raise ValueError('疑问、否定、条件或附加动作，未改动双窗')
    s=join_windows(s)
    head=re.match(r'(?:准备|预备|预监|用)?(?:me([1-8]))?(?:准备|预备|预监)?(双窗)?(?:准备|预备|预监)?的?',s)
    k='v'+head[1] if head[1] else None
    body=s[head.end():]
    if not body and head[2]:return k,{}
    if body in ('左右对调','左右换位','左右互换','左右交换','交换左右窗','换边'):
        return k,{'swap':True}
    body=re.sub('(?:准备|预备|送预监)$','',body)
    verb='(?:换成|换为|改成|改为|替换成|切换到|换|改|放|用|接|给|是)'
    side='([左右])(?:边|侧|窗)?'
    m=re.fullmatch(side+verb+'?([^左右]+?)(?:然后)?'+side+verb+'?([^左右]+)',body)
    if m and (k or head[2]):
        if m[1]==m[3]:raise ValueError('左右窗位重复')
        return k,{m[1]:m[2],m[3]:m[4]}
    m=re.fullmatch(side+verb+'([^左右]+)',body)
    if m:return k,{m[1]:m[2]}
    raise ValueError('双窗请指定左右两路，改单窗请说“右窗换成 DDR2”')

def snapshot(dev):
    data=dev.request('/v1/dictionary?key=shortcut_states')
    return labels(data),{e.get('name'):e.get('value','').lower() for e in xml(data).iter('shortcut_state')}

def fingerprint(values,k):
    mode=values.get(k+'_toggle_mix_effect_mode')
    slot=values.get(k+'_set_mix_effect_bin_index','')
    if mode!='true':return None
    # 实机固件不回读 set_mix_effect_bin_index：Effect 模式已确认时用模板槽标记
    return slot if slot.isdigit() else 'tpl'

def binding_error(values,k):
    if values.get(k+'_toggle_mix_effect_mode')=='false':
        return 'ME'+k[1]+' 当前为 Mix，未启用双窗效果。请在 TC 加载双窗模板，再登记左右层。'
    if not fingerprint(values,k):
        return 'ME'+k[1]+' 未回读有效效果槽，请检查效果模式和模板后再登记'
    return '效果槽 '+fingerprint(values,k)+' 未登记或已变更，请核对左右窗位'

def register(tc,r):
    k=r.get('me','')
    order=r.get('order')
    if not re.fullmatch('v[1-8]',k) or (order!='' and (not isinstance(order,str) or not re.fullmatch('[abcd]{2}',order) or order[0]==order[1])):raise ValueError('窗位无效')
    with tc.io:
        d=tc.dev
        if not d:raise ValueError('请连接真机')
        values=snapshot(d)[1] if order else {}
        slot=fingerprint(values,k)
        with tc.guard:
            if d!=tc.dev or r.get('epoch')!=tc.epoch or not tc.ready():raise ValueError('会话变化，请重新登记')
            if order and not slot:raise ValueError(binding_error(values,k))
            if not hasattr(d,'windows'):d.windows={}
            d.windows.pop(k,None)
            if order:d.windows[k]=(slot,order)
            tc.invalidate()
            tc.log('ME'+k[1]+(' 已登记双窗 '+order.upper() if order else ' 已解除双窗登记'))

def prepare(tc,r,parsed,preferred,program=None):
    explicit,words=parsed
    physical=bool(words) and set(words)<=set('abcd')
    deadline=time.monotonic()+4
    with tc.io:
        with tc.guard:
            d,rows=tc.dev,tc.rows
            if not d:raise ValueError('已断开')
            bindings=dict(getattr(d,'windows',{}))
        table,values=snapshot(d)
        # ME1–3 的外置模板（rehearsal/registry.json）本身就是已核对的窗位定义：
        # Effect 已回读、尚未手工登记时自动按模板图层顺序（AB / ABC）登记，避免再要求“先登记”。
        try:
            import studio
            sides_now=[x for x in '左右' if x in words]
            physical_now=bool(words) and set(words)<=set('abcd')
            for name,tpl in studio.registry().get('templates',{}).items():
                mk='v'+name[2:]
                order=str(tpl.get('layers','')).lower()
                fit=(not words) or physical_now or len(sides_now)==len(order)
                if mk not in bindings and fit and len(order) in (2,3) and set(order)<=set('abcd') and values.get(mk+'_toggle_mix_effect_mode')=='true':
                    bindings[mk]=(fingerprint(values,mk),order)
                    with tc.guard:
                        if not hasattr(d,'windows'):d.windows={}
                        d.windows.setdefault(mk,bindings[mk])
        except Exception:
            pass
        swap='swap' in words
        sides=list(words) if physical else [x for x in '左右' if x in words]
        def targets(table):
            registry=DeviceSignals(table,sources,program)
            return [registry.resolve(words[x],window=True) for x in sides]
        intended=targets(table)
        pair=intended
        if not physical and len(pair)==2 and pair[0]==pair[1]:raise ValueError('两个窗指向同一信号')
        detail=''.join(x.upper()+' → '+v.upper()+' · ' for x,v in zip(sides,pair))
        if not physical:
            detail=('左右对调 · ' if swap else detail.replace(' → ',' '))+'沿用背景 · '
        lights=d.lights()
        def free():return bool(getattr(tc,'free',False))
        def safe(k,lights):
            if free():return True
            return k!=rows[0] and k in lights and not lights[k][0] and lights.get(rows[0],[False])[0]
        if (swap or len(sides)==1) and not physical and not explicit:
            if rows[1] not in bindings:raise ValueError('当前预监未登记双窗，请明确指定 ME 并核对模板')
            explicit=rows[1]
        choices=[rows[1],'v'+preferred[1],*reversed(list(bindings))]
        k=explicit or next((v for v in choices if v in bindings and safe(v,lights) and fingerprint(values,v)==bindings[v][0]),None)
        if not k:raise ValueError(detail+'暂无空闲且已登记的双窗，请在真机面板登记可用 ME')
        detail='ME'+k[1]+' · '+detail
        if not safe(k,lights):raise ValueError(detail+'正在播出或 Tally 不明确，未改动，请选空闲 ME')
        if physical:
            order=list(words)
            def identity(v):
                return (v.get(k+'_toggle_mix_effect_mode'),v.get(k+'_set_mix_effect_bin_index'))
            slot=identity(values)
            if slot[0] not in ('true','false') or (slot[0]!='true' and set(order)&set('cd')):
                raise ValueError(detail+'当前模式不支持该层或未读到模式')
        elif k not in bindings or fingerprint(values,k)!=bindings[k][0]:
            raise ValueError(detail+binding_error(values,k))
        else:
            slot,order=bindings[k]
            def identity(v):return fingerprint(v,k)
        def read(v):
            return {x:v.get(k+'_'+x+'_row_named_input') for x in 'abcd' if x in order or k+'_'+x+'_row_named_input' in values}
        expected=read(values)
        if not all(expected.values()):raise ValueError(detail+'无法回读目标层')
        if not physical and words:
            current=[expected[x] for x in order]
            if swap:
                pair=current[::-1]
                if any(v not in sources or not re.fullmatch('input[0-9]+|ddr[1-4]',v) for v in pair):
                    raise ValueError('换位只支持两路明确的 INPUT 或 DDR 信号')
            elif len(sides)==1:
                new=current.copy()
                new['左右'.index(sides[0])]=pair[0]
                pair=new
            if pair[0]==pair[1]:raise ValueError('两个窗指向同一信号，请核实')
            detail=f'ME{k[1]} · 左 {pair[0].upper()} / 右 {pair[1].upper()} · 沿用背景 · '
        if r.get('direct') is not True or not (tc.quick or tc.arm or free()):return '只读预演 · '+detail+'未发送，请开启预监权限或彩排直控'
        def check():
            tally=d.lights()
            state=d.state()
            with tc.guard:
                tc.tick()
                # prepare 持有 tc.io，轮询线程无法刷新 updated；本次刚读到一致的 state，可证明台面新鲜
                if state==rows and not tc.err:tc.updated=time.monotonic()
                if (tc.dev!=d or tc.rev!=r['rev'] or tc.epoch!=r['epoch'] or not (tc.quick or tc.arm or free()) or tc.busy or
                    not tc.ready() or state!=rows or not safe(k,tally) or time.monotonic()>deadline):
                    raise ValueError('台面、Tally 或权限变化')
        sent=False
        try:
            for row,target in zip(order,pair):
                if expected[row]==target:continue
                check()
                sent=True
                d.write_window(k,row,target)
                expected[row]=target
                until=min(deadline,time.monotonic()+1.75)
                for delay in (.04,.06,.08,.12,.15,.2,.2,.2,.2,.2,.2,.2):
                    if time.monotonic()>=until:break
                    time.sleep(delay)
                    table,v=snapshot(d)
                    if identity(v)!=slot or targets(table)!=intended:raise ValueError('模板或信号名称变化')
                    actual=read(v)
                    if actual==expected:break
                    if any(actual[x]!=expected[x] for x in expected if x!=row):
                        raise ValueError('其他层已变化')
                else:raise ValueError('窗位回读不符')
            check()
        except Exception as e:
            if sent:
                with tc.guard:tc.fault(detail+'可能已修改部分窗位，请核对真机 · '+str(e))
            raise ValueError(detail+('请核对已发送的窗位 · ' if sent else '')+str(e)) from e
    if physical:
        result=detail+('已回读，主 PGM/PVW 未变' if sent else '已是目标信号，未重复发送')
        with tc.guard:
            tc.invalidate()
            tc.log(result)
        return result
    if not sent and rows[1]==k:
        return detail+'已在预监，信号一致，未重复发送'
    try:changed=tc.preview_now(k,r['epoch'],r['rev'])
    except Exception as e:raise ValueError(detail+'窗位已核对，预监未确认 · '+str(e)) from e
    with tc.guard:tc.log(detail+('已送预监' if changed else '预监已核对'))
    return detail+('已送预监，PGM 未变' if changed else '已在预监，PGM 未变')
