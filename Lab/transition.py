"""TriCaster 转场/切换控制（verified on TC2 Elite 8-1-230825）.

主输出与 ME 的 Fade/非 Fade 转场、转场预设、速度、Auto/Take/反向、FTB。
- Fade/非Fade 切换有状态回读（main_background_select_fade 等）
- 速度/预设/时长无直接回读，返回「已发送」
- Auto/Take 以 PGM（主）或 ME 的 A 行信号变化作为回读
需开启彩排直控（tc.free），因为会改变主输出/ME 画面。
"""
import re, sys, time, unicodedata, urllib.parse
from pathlib import Path
from signals import digits
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from Director.tricaster import xml, switcher as parse_switcher

NEG = re.compile(r'吗|是不是|是否|有没有|如果|假如|别|不要|先不|[?？]')


def _clean(text):
    s = unicodedata.normalize('NFKC', str(text)).lower()
    s = s.replace('m/e', 'me').replace('艾美', 'me')
    s = re.sub(r'(?<=\d)\.(?=\d)', '§', s)
    s = digits(s)
    s = re.sub(r'[，,。.!！?？、；;：:\s]+', '', s).replace('§', '.')
    s = re.sub(r'^(?:麻烦你|麻烦|请帮我|请|帮我|帮忙|给我|把|将|给)+', '', s)
    s = re.sub(r'(?:谢谢|1下|一下|吧|啊|哦|哈)+$', '', s)
    return s


def _target(s):
    m = re.search(r'(?:me|合成)([1-8])', s)
    return 'v' + m.group(1) if m else 'main'


def parse(text, resolve=None, ctx=None):
    raw = str(text)
    s = _clean(text)
    if not s:
        return None
    if re.search(r'dsk|音量|静音|独听|播放器|ddr[1-4]|播放|视窗|准备|上到|下掉', s):
        return None
    me = _target(s)
    # 去掉 ME 前缀便于匹配
    core = re.sub(r'(?:me|合成)[1-8]的?', '', s)
    core = re.sub(r'^(?:主输出|主画面|背景|主台)?的?', '', core)
    if NEG.search(core):
        if re.search(r'转场|硬切|take|auto|淡入淡出|淡切|ftb|黑场|切黑', core):
            raise ValueError('疑问、条件或否定未消歧，保持现状')
        return None
    # FTB
    if re.search(r'ftb|切黑|黑场|黑屏|淡入黑场|淡出黑场|切到黑|恢复画面|回到画面|退出黑场|恢复正常画面', core):
        if me != 'main':
            return None
        off = bool(re.search(r'取消|退出|恢复|推出|解除|回来', core))
        return dict(action='ftb', me='main', value=not off, raw=raw)
    # Fade / 非 Fade
    if re.search(r'非淡入淡出|非fade|非fade转场|上次.{0,4}非淡入淡出|上一个非淡入淡出|非淡切', core):
        return dict(action='nonfade', me=me, raw=raw)
    if re.search(r'淡入淡出|淡切|fade|淡入淡出转场|选淡入淡出|用淡入淡出', core):
        return dict(action='fade', me=me, raw=raw)
    # 预设 next/prev/index（digits 已把「一」转为 1）
    if re.search(r'下(?:1)?个?转场|下1转场|转场下(?:1)?个|下(?:1)?个?预设|下1预设', core):
        return dict(action='next', me=me, raw=raw)
    if re.search(r'上(?:1)?个?转场|上1转场|转场上(?:1)?个|上(?:1)?个?预设|上1预设', core):
        return dict(action='prev', me=me, raw=raw)
    m = re.search(r'(?:转场预设|预设|转场)(?:第)?([0-9]+)(?:个|号)?', core) or re.search(r'第([0-9]+)(?:个|号)?转场', core)
    if m:
        n = int(m.group(1))
        if not 1 <= n <= 64:
            raise ValueError('转场预设序号需在 1 到 64 之间')
        return dict(action='index', me=me, index=n, raw=raw)
    # 速度
    if re.search(r'快速转场|快转|快速切换|快切转场|转场快', core):
        return dict(action='speed', me=me, speed='fast', raw=raw)
    if re.search(r'中速转场|中速切换|中速', core) and '转' in core:
        return dict(action='speed', me=me, speed='medium', raw=raw)
    if re.search(r'慢速转场|慢转|慢速切换|转场慢', core):
        return dict(action='speed', me=me, speed='slow', raw=raw)
    m = re.search(r'(?:转场时间|转场时长|转场速度|转场)(?:调到|设为|改为|设成|到|为)?([0-9]+(?:\.[0-9]+)?)秒', core)
    if m:
        sec = float(m.group(1))
        if not 0.1 <= sec <= 20:
            raise ValueError('转场时长需在 0.1 到 20 秒之间')
        return dict(action='duration', me=me, seconds=sec, raw=raw)
    # 反向
    if re.search(r'反向转场|反向自动|倒放转场|反着转|往回转', core):
        if me != 'main':
            return None
        return dict(action='reverse', me='main', raw=raw)
    # Take / Auto
    if re.search(r'^(?:硬切|直切|直接切|take|切入|切)$', core) or re.search(r'走take|硬切出去|执行take', core):
        return dict(action='take', me=me, raw=raw)
    if re.search(r'自动转场|^auto$|走auto|自动切换|自动渐变|做转场|执行转场|开始转场|转场$', core):
        return dict(action='auto', me=me, raw=raw)
    return None


def _shortcut(prefix):
    return prefix


def _prefix(me):
    return 'main_background' if me == 'main' else me + '_background'


def _sc(dev, name, value=None):
    q = {'name': name}
    if value is not None:
        q['value'] = str(value)
    return dev.request('/v1/shortcut?' + urllib.parse.urlencode(q))


def _states(dev):
    raw = dev.request('/v1/dictionary?key=shortcut_states')
    return {e.get('name'): e.get('value', '') for e in xml(raw).iter('shortcut_state')}


def _switcher(dev):
    return parse_switcher(dev.request('/v1/dictionary?key=switcher'))


def _wait_state(dev, key, want, timeout=4.5, step=.2):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        if _states(dev).get(key) == want:
            return True
        time.sleep(step)
    return False


def apply(tc, cmd, r=None):
    act = cmd['action']
    me = cmd.get('me', 'main')
    label = '主输出' if me == 'main' else 'ME' + me[1:]
    pref = _prefix(me)
    with tc.io:
        dev = tc.dev
        if not dev or not tc.ready():
            raise ValueError('请等待 TC2 稳定回读后再操作转场')
        if r is not None and (r.get('epoch'), r.get('rev')) != (tc.epoch, tc.rev):
            raise ValueError('台面已变化，请重新发令')
        if not getattr(tc, 'free', False):
            raise ValueError('转场/切出会改变主输出画面，请先开启「彩排直控」再操作')
        st = _states(dev)
        before_main, before_pvw, _ = parse_switcher(dev.request('/v1/dictionary?key=switcher'))
        if act in ('fade', 'nonfade'):
            key = pref + '_select_fade'
            want = 'true' if act == 'fade' else 'false'
            if key not in st:
                raise ValueError('TC 未提供 %s 转场选择状态' % label)
            if st.get(key) == want:
                msg = '%s 转场已是%s，未重复发送' % (label, '淡入淡出' if act == 'fade' else '非淡入淡出')
            else:
                _sc(dev, pref + ('_select_fade' if act == 'fade' else '_select_saved_nonfade_transition'))
                if not _wait_state(dev, key, want, timeout=4.2):
                    raise ValueError('%s 转场选择写入后回读不符（期望 %s）' % (label, want))
                msg = '%s 转场已选%s · 已回读' % (label, '淡入淡出' if act == 'fade' else '上次非淡入淡出')
        elif act in ('next', 'prev', 'index'):
            name = {'next': pref + '_select_next', 'prev': pref + '_select_prev', 'index': pref + '_select_index'}[act]
            if act == 'index':
                _sc(dev, name, cmd['index'])
                msg = '%s 转场预设 %d · 已发送（无回读，以画面为准）' % (label, cmd['index'])
            else:
                _sc(dev, name)
                msg = '%s 转场预设%s · 已发送（无回读，以画面为准）' % (label, '下一个' if act == 'next' else '上一个')
        elif act == 'speed':
            name = (pref + '_' + cmd['speed']) if me == 'main' else (me + '_' + cmd['speed'])
            _sc(dev, name)
            msg = '%s 转场速度 %s · 已发送（无回读）' % (label, {'fast': '快速', 'medium': '中速', 'slow': '慢速'}[cmd['speed']])
        elif act == 'duration':
            name = 'main_speed' if me == 'main' else me + '_speed'
            _sc(dev, name, cmd['seconds'])
            msg = '%s 转场时长 %.1f 秒 · 已发送（无回读）' % (label, cmd['seconds'])
        elif act == 'take':
            if me == 'main':
                if before_main == before_pvw:
                    raise ValueError('预监与主输出相同，硬切不会产生变化')
                _sc(dev, 'main_background_take')
                if not _wait_switcher(dev, before_pvw, timeout=4.0):
                    raise ValueError('主输出硬切后回读不符（预监未切出）')
                msg = '主输出硬切完成：%s → %s · 已回读' % (before_main.upper(), before_pvw.upper())
            else:
                # ME 内部 PGM 不经 shortcut_states 回读（A 行只是选中源，不会因 take 改变）；
                # 为避免假成功，如实标明「已发送、以 ME 画面为准」。
                _sc(dev, me + '_take')
                time.sleep(1.1)
                msg = '%s 硬切 · 已发送（ME 内部输出无状态回读，以画面为准）' % label
        elif act == 'auto':
            if me == 'main':
                if before_main == before_pvw:
                    raise ValueError('预监与主输出相同，自动转场不会产生变化')
                _sc(dev, 'main_background_auto', 'true')
                if not _wait_switcher(dev, before_pvw, timeout=6.5):
                    raise ValueError('主输出自动转场未完成或回读不符')
                msg = '主输出自动转场完成：%s → %s · 已回读' % (before_main.upper(), before_pvw.upper())
            else:
                _sc(dev, me + '_auto', 'true')
                time.sleep(1.4)
                msg = '%s 自动转场 · 已发送（ME 内部输出无状态回读，以画面为准）' % label
        elif act == 'reverse':
            _sc(dev, 'main_background_reversed_auto', 'true')
            stable = _wait_stable(dev, timeout=6.5)
            msg = '主输出反向转场 · 已发送' + (' · 已回读稳定' if stable else '（以画面为准）')
        elif act == 'ftb':
            cur = st.get('main_ftb_take') == 'true'
            want = bool(cmd['value'])
            if cur == want:
                msg = '主输出已%s，未重复发送' % ('黑场' if cur else '正常画面')
            else:
                _sc(dev, 'main_ftb_take')
                if not _wait_state(dev, 'main_ftb_take', 'true' if want else 'false', timeout=4.5):
                    raise ValueError('黑场切换后回读不符')
                msg = '主输出' + ('已切黑场（FTB）' if want else '已退出黑场') + ' · 已回读'
        else:
            raise ValueError('不支持的转场动作')
        with tc.guard:
            tc.updated = time.monotonic()
            tc.invalidate()
            tc.log(msg)
        return msg


def _wait_stable(dev, timeout=6.5, step=.2):
    until = time.monotonic() + timeout
    time.sleep(.35)
    while time.monotonic() < until:
        try:
            _, _, stable = parse_switcher(dev.request('/v1/dictionary?key=switcher'))
            if stable:
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


def _wait_switcher(dev, want_main, timeout=6.5, step=.2):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            m, p, _ = parse_switcher(dev.request('/v1/dictionary?key=switcher'))
            if m == want_main:
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


def _wait_me_swap(dev, me, before_a, timeout=6.5, step=.2):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            cur = _states(dev).get(me + '_a_row_named_input')
            if cur and cur != before_a:
                return True
        except Exception:
            pass
        time.sleep(step)
    return False
