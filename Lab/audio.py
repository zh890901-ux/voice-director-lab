"""TriCaster 音频混音控制（verified on TC2 Elite 8-1-230825 / HTTP 5952）.

可写并回读：input{n}/aux{n}/ddr{n}/gfx{n}/master/v{n} 的 volume(dB)、mute、solo；
另有 follow 等。状态回读有约 1.6 秒延迟（shortcut_states 轮询），因此写入后必须
等待目标值出现才算成功，避免「发了但没生效」的假成功。
写操作会改动主输出声音，必须开启彩排直控（tc.free）。
"""
import re, time, unicodedata, urllib.parse
from signals import digits

MIN_DB, MAX_DB = -80.0, 12.0
SOFT_DB = 2.0  # “大一点/小一点/加一点”的默认步进


def _clean(text):
    s = unicodedata.normalize('NFKC', str(text)).lower()
    s = s.replace('d b', 'db').replace('分贝', 'db')
    s = s.replace('两个db', '2db').replace('半个db', '0.5db').replace('半分db', '0.5db')
    s = s.replace('一点', '\x01点').replace('一些', '\x02些').replace('一下', '\x03下')
    s = re.sub(r'(?<=\d)\.(?=\d)', '\x04', s)
    s = digits(s)
    s = re.sub(r'[，,。.!！?？、；;：:\s]+', '', s)
    s = s.replace('\x04', '.').replace('\x01点', '一点').replace('\x02些', '一些').replace('\x03下', '一下')
    s = re.sub(r'^(?:麻烦你|麻烦|请帮我|请|帮我|帮忙|给我|把|将|给)+', '', s)
    s = re.sub(r'(?:谢谢|一下|吧|啊|哦|哈)+$', '', s)
    return s


def _specials():
    out = {}
    for w in ('主输出', '总输出', '主控', '主总线', '总音量', '总推子', '主推子', 'master', '总线', '主混音'):
        out[w] = 'master'
    for w in ('辅助', 'aux'):
        for n in range(1, 9):
            out[w + str(n)] = 'aux' + str(n)
            out[w + '零' + str(n)] = 'aux' + str(n)
    for w in ('播放器', '播放机', 'ddr', '回放器', '回放'):
        for n in range(1, 5):
            out[w + str(n)] = 'ddr' + str(n)
    for w in ('图形', 'gfx'):
        for n in range(1, 3):
            out[w + str(n)] = 'gfx' + str(n)
    for n in range(1, 33):
        out['输入' + str(n)] = 'input' + str(n)
        out['input' + str(n)] = 'input' + str(n)
        out['通道' + str(n)] = 'input' + str(n)
    for n in range(1, 9):
        out['me' + str(n)] = 'v' + str(n)
        out['合成' + str(n)] = 'v' + str(n)
    return out


SPECIALS = _specials()
AUDIO_WORDS = re.compile(r'音量|声音|db|分贝|静音|独听|单独听|只听|推子|话筒|麦克风|麦|主输出|总输出|开声|关声|solo|mute|volume|大一点|小一点|大点|小点|大声点|小声点|声')
NEG = re.compile(r'吗|是不是|是否|有没有|多少|多大|怎么|为什么|如果|假如|别|不要|先不|等一下|他说|说错|试试|测试|还是|算了|等下|先等|不用|[?？]')


def _channel(s, resolve):
    """从规范化口令里提取通道；优先最长匹配特殊词，其次走节目信号解析（含别名/角色）。"""
    cands = []
    for w, ch in SPECIALS.items():
        i = s.find(w)
        if i >= 0:
            cands.append((len(w), i, w, ch))
    if resolve is not None:
        try:
            for label in _labels_from(resolve):
                if len(label) >= 2 and label in s:
                    try:
                        ch = resolve(label)
                    except ValueError:
                        continue
                    if re.fullmatch(r'(?:input\d+|aux\d+|ddr[1-4]|gfx[12]|master|v[1-8])', ch or ''):
                        cands.append((len(label), s.find(label), label, ch))
        except Exception:
            pass
    if not cands:
        return None
    cands.sort(key=lambda x: (-x[0], x[1]))
    top = cands[0]
    # 同长度不同通道 → 歧义
    same = {c[3] for c in cands if c[0] == top[0]}
    if len(same) > 1:
        raise ValueError('音频通道不唯一：' + '、'.join(sorted(same)))
    return top[3]


_LABEL_CACHE = {}


def _labels_from(resolve):
    labels = getattr(resolve, 'labels', None)
    if labels is None:
        return []
    if callable(labels):
        try:
            return list(labels())
        except Exception:
            return []
    return list(labels)


def _num(tok):
    tok = tok.replace('负', '-').replace('正', '+')
    try:
        return float(tok)
    except Exception:
        return None


def _fmt(v):
    return str(int(round(v))) if abs(v - round(v)) < 0.05 else ('%.1f' % v)


def parse(text, resolve=None, ctx=None):
    """解析音频口令。返回 dict 或 None；明显是音频口令但无法安全执行时抛 ValueError。
    动作: set / delta / mute / solo / query"""
    raw = str(text)
    s = _clean(text)
    if not s or not AUDIO_WORDS.search(s):
        return None
    if re.fullmatch(r'(?:取消|关闭|停用|清掉|关掉)(?:所有|全部)?独听|(?:所有|全部)(?:通道)?取消独听', s):
        return dict(action='solo_all', channel='', value=False, raw=raw)
    # 混合了其它设备动作（多动作口令）时不在本模块猜测，交给整体拒绝/澄清
    if re.search(r'dsk|视窗|准备|预监|切出|切到|硬切|转场|上到|下掉|切黑|自动播放|循环|下一条|上一条|淡入|淡出', s):
        return None
    question = bool(NEG.search(s))
    # 通道
    ch = _channel(s, resolve)
    # 动作判定
    delta = None
    if re.search(r'(?:取消|关闭|关掉|退出|停止|恢复|解除|别|不要).{0,4}独听|取消独听|关掉独听', s):
        action, val = 'solo', False
    elif re.search(r'独听|单独听|只听', s):
        action, val = 'solo', True
        if '取消' in s or '关' in s or '停' in s:
            action, val = 'solo', False
    elif (re.search(r'(?:(?:解除|取消|恢复|打开|开启|放开|恢复).{0,6}(?:静音|声音|话筒|麦克风|麦)|(?:静音|声音|话筒|麦克风|麦).{0,4}(?:打开|开启|恢复|解除|取消)|(?:开声|开麦|解静音|取消静音|解除静音|打开声音|恢复声音))', s)
          and not re.search(r'关闭|关掉|关了|把.{0,4}关', s)):
        action, val = 'mute', False
    elif re.search(r'静音|关声|关掉|关闭|关了|闭麦|关麦|关一下|把麦关|收掉声音|停止声音', s):
        action, val = 'mute', True
    else:
        # 音量设定：调到/设为/拉到/改为 + 数字 db
        m = re.search(r'(?:调到|调成|调至|设为|设置为|设置成|改为|改成|拉到|拉至|设成|放到|定在|到|至|为)\s*((?:负|[+-])?\s*[0-9]+(?:\.[0-9]+)?)\s*(?:db)?(?:左右)?$', s)
        if m and re.search(r'调|设|改|拉|放|定|到|至', s):
            action, val = 'set', _num(m.group(1).replace(' ', ''))
        else:
            pos_kw = re.search(r'加(?!坡)|增加|提高|推高|推起|拉高|调高|增大|上调|升|往上|大一点|大点|大一些|高一点|大声点', s)
            neg_kw = re.search(r'减|降|降低|拉低|调低|压低|缩小|小一点|小点|小一些|低一点|收一点|小声点|往下|下来|低|收', s)
            if pos_kw or neg_kw:
                amount = None
                md = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*(?:db|分贝)', s)
                if md:
                    amount = float(md.group(1))
                else:
                    mv = re.search(r'(?:加|增加|提高|推高|推起|拉高|调高|增大|上调|升|减|减少|降低|拉低|调低|压低|缩小|下调|收|推|拉)[^0-9]{0,10}([0-9]+(?:\.[0-9]+)?)', s)
                    if mv:
                        amount = float(mv.group(1))
                if amount is None:
                    amount = SOFT_DB
                positive = re.search(r'加(?!坡)|增加|提高|推高|推起|拉高|调高|增大|上调|升|往上|大一点|大点|大一些|高一点|大声点', s)
                delta = amount if positive else -amount
            if delta is not None:
                action, val = 'delta', delta
            else:
                md = re.search(r'((?:负|[+-])?\s*[0-9]+(?:\.[0-9]+)?)\s*db$', s)
                if md:
                    action, val = 'set', _num(md.group(1).replace(' ', ''))
                else:
                    action, val = None, None
    # 纯问答：「XX 音量多少 / 声音状态 / 有没有声音」
    if action is None and ch and re.search(r'状态|多少|多大|怎么|为什么|多少分贝|有没有声|有声没', s):
        return dict(action='query', channel=ch, raw=raw)
    if action is None and question and re.search(r'吗|多少|多大|是不是|是否|有没有|状态|如何|什么', s):
        if ch:
            return dict(action='query', channel=ch, raw=raw)
        return None
    # “太小/太吵”这类抱怨句，方向与字面相反：按明确方向处理
    if re.search(r'太小|不够大|听不清|偏小|声音小(?:了|啦)?$', s) and not re.search(r'小一点|小点|减小|小\d', s):
        return dict(action='delta', channel=ch, value=SOFT_DB, raw=raw) if ch else None
    if re.search(r'太大|太响|太吵|偏大|声音大(?:了|啦)?$', s) and not re.search(r'大一点|大点|加大|大\d', s):
        return dict(action='delta', channel=ch, value=-SOFT_DB, raw=raw) if ch else None
    if action is None:
        return None
    if question:
        if action in ('mute', 'solo', 'set', 'delta') and re.search(r'多少|多大|怎么|为什么|是不是|是否|有没有|吗|[?？]', s):
            return dict(action='query', channel=ch, raw=raw) if ch else None
        raise ValueError('疑问、条件或否定未消歧，保持现状')
    if not ch:
        raise ValueError('请说明音频通道，例如「主持人」「上海记者」「主输出」「辅助1」')
    if ch.startswith('v') and ctx is not None:
        pass
    if action == 'delta' and not val:
        raise ValueError('调节量无效')
    if action in ('set', 'delta'):
        val = float(val)
        if action == 'set' and not (MIN_DB <= val <= MAX_DB):
            raise ValueError('音量需在 %d 到 %d dB 之间' % (MIN_DB, MAX_DB))
        if action == 'delta' and abs(val) > 40:
            raise ValueError('单次调节幅度过大（最多 40 dB）')
    return dict(action=action, channel=ch, value=val if action in ('set', 'delta') else bool(val), raw=raw)


def _states(dev):
    from Director.tricaster import xml
    raw = dev.request('/v1/dictionary?key=shortcut_states')
    return {e.get('name'): e.get('value', '') for e in xml(raw).iter('shortcut_state')}


def _sc(dev, name, value=None):
    q = {'name': name}
    if value is not None:
        q['value'] = str(value)
    return dev.request('/v1/shortcut?' + urllib.parse.urlencode(q))


def _wait(dev, key, want, timeout=3.6, step=.18):
    until = time.monotonic() + timeout
    last = None
    while time.monotonic() < until:
        try:
            last = _states(dev).get(key)
        except Exception:
            last = None
        if want(last):
            return True
        time.sleep(step)
    return False


def _f(v, default=0.0):
    try:
        return float(v)
    except Exception:
        return default


def apply(tc, cmd, r=None):
    act = cmd['action']
    ch = cmd.get('channel') or ''
    vol_key, mute_key, solo_key = ch + '_volume', ch + '_mute', ch + '_solo'
    with tc.io:
        dev = tc.dev
        if not dev or not tc.ready():
            raise ValueError('请等待 TC2 稳定回读后再操作音频')
        if r is not None and (r.get('epoch'), r.get('rev')) != (tc.epoch, tc.rev):
            raise ValueError('台面已变化，请重新发令')
        st = _states(dev)
        if act == 'solo_all':
            if not getattr(tc, 'free', False):
                raise ValueError('音频改动会影响主输出声音，请先开启「彩排直控」再操作')
            active = [k for k, v in st.items() if k.endswith('_solo') and v == 'true']
            if not active:
                return '当前没有通道处于独听状态'
            for k in active:
                _sc(dev, k, 'false')
            left = []
            until = time.monotonic() + 4.5
            while time.monotonic() < until:
                now = _states(dev)
                left = [k for k in active if now.get(k) == 'true']
                if not left:
                    break
                time.sleep(.25)
            if left:
                raise ValueError('取消独听回读不符：' + ', '.join(left))
            msg = '已取消全部独听（%d 个通道） · 已回读' % len(active)
            with tc.guard:
                tc.updated = time.monotonic(); tc.invalidate(); tc.log(msg)
            return msg
        if vol_key not in st:
            raise ValueError('TC 没有通道 %s 的音频控制（%s 不存在）' % (ch.upper(), vol_key))
        label = ch.upper()
        if act == 'query':
            vol = _f(st.get(vol_key))
            mut = st.get(mute_key, 'false') == 'true'
            sol = st.get(solo_key, 'false') == 'true'
            return '%s · %.1f dB · %s%s' % (label, vol, '静音' if mut else '未静音', ' · 独听中' if sol else '')
        if not getattr(tc, 'free', False):
            raise ValueError('音频改动会影响主输出声音，请先开启「彩排直控」再操作')
        ctx = ''
        if act in ('mute', 'solo'):
            key = mute_key if act == 'mute' else solo_key
            want = 'true' if cmd['value'] else 'false'
            if st.get(key) == want:
                msg = '%s 已是%s状态，未重复发送' % (label, ('静音' if cmd['value'] else '未静音') if act == 'mute' else ('独听' if cmd['value'] else '未独听'))
            else:
                _sc(dev, key, want)
                if not _wait(dev, key, lambda v: v == want, timeout=4.2):
                    now = _states(dev).get(key)
                    raise ValueError('%s %s写入后回读不符（期望 %s，读到 %s）' % (label, key, want, now))
                if act == 'mute':
                    msg = label + (' 已静音' if cmd['value'] else ' 已解除静音') + ' · 已回读'
                else:
                    msg = label + (' 独听已开启' if cmd['value'] else ' 独听已关闭') + ' · 已回读'
            if ctx:
                msg += ctx
        else:
            cur = _f(st.get(vol_key))
            if act == 'set':
                target = round(cmd['value'], 1)
            else:
                target = round(cur + cmd['value'], 1)
                if target < MIN_DB:
                    target = MIN_DB
                if target > MAX_DB:
                    target = MAX_DB
            if abs(target - cur) < 0.05:
                msg = '%s 音量已是 %.1f dB，未重复发送' % (label, cur)
            else:
                _sc(dev, vol_key, _fmt(target))
                if not _wait(dev, vol_key, lambda v: v is not None and abs(_f(v, 999) - target) <= 0.11, timeout=4.2):
                    now = _states(dev).get(vol_key)
                    raise ValueError('%s 音量写入后回读不符（期望 %.1f，读到 %s）' % (label, target, now))
                word = ('%.1f → %.1f dB' % (cur, target)) if act == 'delta' else ('%.1f dB' % target)
                msg = '%s 音量 %s · 已回读' % (label, word)
        with tc.guard:
            tc.updated = time.monotonic()
            tc.invalidate()
            tc.log(msg)
        return msg
