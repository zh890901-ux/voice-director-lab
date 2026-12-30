"""TriCaster 媒体播放器（DDR1–4 / GFX1–2）控制（verified on TC2 Elite 8-1-230825）.

已验证：
- ddrN_play / ddrN_stop 状态回读（约 1.6s 延迟）
- ddrN_play_file：参数必须作为独立查询参数传 path（与 index），不能只塞 value
- loop/autoplay：带 value=true/false 显式置位并回读
- forward/back/move_playhead_to_clip：已发送无回读
写操作需开启彩排直控（tc.free）。
"""
import re, time, unicodedata, urllib.parse
from signals import digits

PLAYERS = {f'ddr{i}': i for i in range(1, 5)}
PLAYERS.update({f'gfx{i}': i for i in range(1, 3)})
DISPLAY = {'ddr1': 'DDR1', 'ddr2': 'DDR2', 'ddr3': 'DDR3', 'ddr4': 'DDR4', 'gfx1': 'GFX1', 'gfx2': 'GFX2'}
NEG = re.compile(r'吗|是不是|是否|有没有|如果|假如|别|不要|先不|[?？]')


def _clean(text):
    s = unicodedata.normalize('NFKC', str(text)).lower()
    s = digits(s)
    s = s.replace('播放器', '播放器').replace('播放机', '播放器').replace('回放器', '播放器').replace('播放盒', '播放器')
    s = re.sub(r'[，,。.!！?？、；;：:\s]+', '', s)
    s = re.sub(r'^(?:麻烦你|麻烦|请帮我|请|帮我|帮忙|给我|把|将|给)+', '', s)
    s = re.sub(r'(?:谢谢|1下|一下|吧|啊|哦|哈)+$', '', s)
    return s


def _canon(label):
    """片花一 / 片花1 / 片花01 归一到同一写法作匹配。"""
    x = re.sub(r'\s+', '', unicodedata.normalize('NFKC', str(label)).lower())
    x = digits(x)
    x = re.sub(r'(\d+)', lambda m: str(int(m.group(1))), x)
    return x


def _player(s):
    m = re.search(r'(?:ddr|播放器|播放机|回放器?)\s*([1-4])', s)
    if m:
        return 'ddr' + m.group(1)
    m = re.search(r'(?:gfx|图形)\s*([1-2])', s)
    if m:
        return 'gfx' + m.group(1)
    if re.search(r'播放器|播放机|ddr', s):
        raise ValueError('请说明播放器编号，例如 DDR1、播放器二')
    return None


def _find_clip(rest, entries):
    """按绑定名（支持片花一/片花01）找素材条目；返回 (entry, 数字序号或None)。"""
    c = _canon(rest)
    if not c:
        return None, None
    for i, e in enumerate(entries):
        name = _canon(e.get('name', ''))
        if name and (c == name or c == name + '片' or c.startswith(name)):
            return e, i + 1
    return None, None


def parse(text, resolve=None, ctx=None, media=None):
    """解析播放器口令。media: {'ddr1':[{'name','path'}...], ...}。返回 dict / None。"""
    raw = str(text)
    s = _clean(text)
    if not s:
        return None
    p = _player(s)
    if not p:
        if re.search(r'循环|自动播放|选第\d+条|下一条|上一条', s) and re.search(r'播放器|ddr|gfx|图形', s):
            raise ValueError('请说明播放器编号，例如 DDR1、播放器二')
        return None
    if re.search(r'音量|静音|独听|推子|分贝|db|转场|dsk|视窗|准备|预监|切出|上到|下掉|淡入|切黑', s):
        return None
    player = DISPLAY[p]
    rest = re.sub(r'(?:ddr|播放器|播放机|回放器?|gfx|图形)\s*[1-4]', '', s)
    rest = re.sub(r'^(?:的|把|将|给|请|让)+', '', rest)
    media = media or {}
    entries = media.get(p, []) if isinstance(media, dict) else []
    off = bool(re.search(r'取消|关闭|关掉|停止|别|不要|退出', rest))
    # 状态问答
    if re.search(r'(?:在播|播放|停).{0,3}吗|状态|播了没|停了没|在放吗', rest):
        return dict(action='query', player=p, raw=raw)
    if NEG.search(rest):
        raise ValueError('疑问、条件或否定未消歧，保持现状')
    # 顺序/循环/自动（digits 已把「一」转为 1）
    if re.search(r'下1条|下1个|下1段|下1片|下段|下片|后1条|下个|下一个', rest):
        return dict(action='forward', player=p, raw=raw)
    if re.search(r'上1条|上1个|上1段|上1片|上段|上片|前1条|上个|上一个', rest):
        return dict(action='back', player=p, raw=raw)
    if '循环' in rest:
        return dict(action='loop', player=p, value=not off, raw=raw)
    if '自动播放' in rest:
        return dict(action='autoplay', player=p, value=not off, raw=raw)
    if re.search(r'^暂停|暂停$|暂停播放', rest):
        return dict(action='pause', player=p, raw=raw)
    if re.search(r'停止|停掉|停$|^停|结束|关掉|关闭', rest):
        return dict(action='stop', player=p, raw=raw)
    m = re.search(r'选第([0-9]+)条', rest)
    if m:
        n = int(m.group(1))
        if not 1 <= n <= 99:
            raise ValueError('素材序号需在 1 到 99 之间')
        return dict(action='select', player=p, index=n, raw=raw)
    if re.search(r'播放|起播|播|开始放|开始播|走片|放1下', rest):
        m = re.search(r'第([0-9]+)条', rest)
        if m:
            return dict(action='play', player=p, index=int(m.group(1)), raw=raw)
        rest2 = re.sub(r'开始播放|开始放|开始播|播放|起播|走片|放1下|^播', '', rest)
        rest2 = re.sub(r'^(?:素材|片子|这条|的)+', '', rest2)
        if rest2:
            e, idx = _find_clip(rest2, entries)
            if e and e.get('path'):
                return dict(action='play', player=p, path=e['path'], clip=e.get('name'), raw=raw)
            if e and not e.get('path'):
                raise ValueError('素材「%s」尚未绑定 TC 可播放路径，请在总控页绑定' % e.get('name'))
            raise ValueError('未找到素材「%s」；%s 可用素材：%s' % (
                rest2, player, '、'.join(x.get('name', '') for x in entries) or '（尚未绑定）'))
        return dict(action='play', player=p, raw=raw)
    if NEG.search(s):
        raise ValueError('疑问、条件或否定未消歧，保持现状')
    # 只给素材名（如「播放器一 片花01」）
    if entries:
        e, _ = _find_clip(rest, entries)
        if e and e.get('path'):
            return dict(action='play', player=p, path=e['path'], clip=e.get('name'), raw=raw)
    return None


def _states(dev):
    from Director.tricaster import xml
    raw = dev.request('/v1/dictionary?key=shortcut_states')
    return {e.get('name'): e.get('value', '') for e in xml(raw).iter('shortcut_state')}


def _sc(dev, name, value=None, extra=None):
    q = {'name': name}
    if value is not None:
        q['value'] = str(value)
    for k, v in (extra or {}).items():
        q[k] = v
    return dev.request('/v1/shortcut?' + urllib.parse.urlencode(q))


def _wait(dev, key, pred, timeout=5.0, step=.2):
    until = time.monotonic() + timeout
    last = None
    while time.monotonic() < until:
        try:
            last = _states(dev).get(key)
        except Exception:
            last = None
        if pred(last):
            return True
        time.sleep(step)
    return False


def apply(tc, cmd, r=None):
    p = cmd['player']
    act = cmd['action']
    label = DISPLAY[p]
    play_key, stop_key = p + '_play', p + '_stop'
    with tc.io:
        dev = tc.dev
        if not dev or not tc.ready():
            raise ValueError('请等待 TC2 稳定回读后再操作播放器')
        if r is not None and (r.get('epoch'), r.get('rev')) != (tc.epoch, tc.rev):
            raise ValueError('台面已变化，请重新发令')
        st = _states(dev)
        if play_key not in st:
            raise ValueError('TC 没有 %s 的状态回读（%s 不存在）' % (label, play_key))
        playing = st.get(play_key) == 'true'
        if act == 'query':
            return '%s · %s · %s' % (label, '正在播放' if playing else '已停止', '循环开' if st.get(p + '_loop_mode_toggle') == 'true' else '循环关')
        if not getattr(tc, 'free', False):
            raise ValueError('播放器操作可能影响主输出，请先开启「彩排直控」再操作')
        if act == 'play':
            if 'path' in cmd:
                _sc(dev, p + '_play_file', None, extra={'path': cmd['path'], 'index': '0'})
                name = cmd.get('clip') or cmd['path'].split('\\')[-1]
            elif 'index' in cmd:
                _sc(dev, p + '_move_playhead_to_clip', cmd['index'])
                time.sleep(.3)
                _sc(dev, p + '_play')
                name = '第 %d 条' % cmd['index']
            else:
                _sc(dev, p + '_play')
                name = ''
            if not _wait(dev, play_key, lambda v: v == 'true', timeout=5.0):
                raise ValueError('%s 未开始播放（可能播放列表为空或路径无效），请检查素材后重试' % label)
            msg = '%s 播放%s · 已回读' % (label, ('「' + name + '」') if name else '')
        elif act == 'stop':
            if not playing and st.get(stop_key) == 'true':
                msg = '%s 已是停止状态，未重复发送' % label
            else:
                _sc(dev, p + '_stop')
                if not _wait(dev, play_key, lambda v: v == 'false', timeout=4.5):
                    raise ValueError('%s 停止后回读不符' % label)
                msg = '%s 已停止 · 已回读' % label
        elif act == 'pause':
            _sc(dev, p + '_play_toggle')
            want = 'false' if playing else 'true'
            if not _wait(dev, play_key, lambda v: v == want, timeout=4.5):
                raise ValueError('%s 暂停切换后回读不符' % label)
            msg = '%s %s · 已回读' % (label, '已暂停' if playing else '继续播放')
        elif act in ('loop', 'autoplay'):
            key = p + ('_loop_mode_toggle' if act == 'loop' else '_autoplay_mode_toggle')
            want = 'true' if cmd['value'] else 'false'
            if st.get(key) == want:
                msg = '%s %s已%s，未重复发送' % (label, '循环' if act == 'loop' else '自动播放', '开启' if cmd['value'] else '关闭')
            else:
                _sc(dev, key, want)
                if not _wait(dev, key, lambda v: v == want, timeout=4.2):
                    raise ValueError('%s %s写入后回读不符' % (label, key))
                msg = '%s %s已%s · 已回读' % (label, '循环' if act == 'loop' else '自动播放', '开启' if cmd['value'] else '关闭')
        elif act == 'forward':
            _sc(dev, p + '_forward')
            msg = '%s 下一条 · 已发送（无回读，以画面为准）' % label
        elif act == 'back':
            _sc(dev, p + '_back')
            msg = '%s 上一条 · 已发送（无回读，以画面为准）' % label
        elif act == 'select':
            _sc(dev, p + '_move_playhead_to_clip', cmd['index'])
            msg = '%s 选第 %d 条 · 已发送（无回读）' % (label, cmd['index'])
        else:
            raise ValueError('不支持的播放器动作')
        with tc.guard:
            tc.updated = time.monotonic()
            tc.invalidate()
            tc.log(msg)
        return msg
