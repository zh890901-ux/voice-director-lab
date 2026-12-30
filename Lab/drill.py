"""真机演练台：快照 → 逐条真实口令（走与语音相同的 /tc plan 链路）→ 回读断言 → 自动还原基线。

用法:
  ./.venv/bin/python drill.py [--port 18778] [--limit N]
读取: corpus/corpus.jsonl（用例与期望）、TC2 /v1/dictionary?key=shortcut_states|switcher
输出: drill_report.json + 控制台摘要
安全: 仅操作测试机；结束时必定恢复 PGM/PVW、DSK、ME 层、音频、转场、DDR 并关闭彩排直控。
"""
import argparse, http.client, json, re, sys, time
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import labclient
from Director.tricaster import xml, switcher as parse_switcher

TC_HOST, TC_PORT = '192.168.100.2', 5952

# 离线夹具：仅用于把期望里的中文标签（上海记者 / camera一 / DDR2）换算成 TC 源 id 作断言
import agent, program_info, studio
from signals import DeviceSignals
from Director.domain import sources as _SOURCES
_TABLE = json.loads((HERE / 'corpus' / 'fixture_table.json').read_text(encoding='utf-8'))
_PROGRAM = agent.program_config(json.loads((HERE / '节目信息.json').read_text(encoding='utf-8')))
_CAT = DeviceSignals(_TABLE, _SOURCES, _PROGRAM)
try:
    for _i, _role in enumerate(studio.registry().get('roles') or []):
        _ch = f'input{_i + 1}'
        if _role and _ch in _TABLE and _role not in _CAT.aliases and _role not in _CAT.conflicts and _role not in _CAT.unresolved:
            _CAT.aliases[_role] = _ch
    for _k, _v in (program_info.load().get('aliases') or {}).items():
        if _k not in _CAT.conflicts and _k not in _CAT.unresolved and _v in _TABLE:
            _CAT.aliases.setdefault(_k, _v)
except Exception:
    pass


def resolve_label(w):
    try:
        return _CAT.resolve(w)
    except Exception:
        return str(w).lower()


class TC:
    def __init__(self):
        self.notes = []

    def _raw(self, path, timeout=3.0):
        c = http.client.HTTPConnection(TC_HOST, TC_PORT, timeout=timeout)
        try:
            c.request('GET', path, headers={'Connection': 'close'})
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    def states(self):
        st, data = self._raw('/v1/dictionary?key=shortcut_states')
        if st != 200:
            raise RuntimeError('states HTTP %s' % st)
        return {e.get('name'): e.get('value', '') for e in xml(data).iter('shortcut_state')}

    def sw(self):
        st, data = self._raw('/v1/dictionary?key=switcher')
        if st != 200:
            raise RuntimeError('switcher HTTP %s' % st)
        return parse_switcher(data)

    def sc(self, name, value=None, extra=None):
        q = {'name': name}
        if value is not None:
            q['value'] = str(value)
        for k, v in (extra or {}).items():
            q[k] = v
        return self._raw('/v1/shortcut?' + urlencode(q))


def pick(rows, domain, pred=None, n=1, offset=0):
    out = [r for r in rows if r['domain'] == domain and (pred is None or pred(r))]
    return out[offset:offset + n]


def build_cases(rows):
    cases = []

    def find(dom, txt, pred=None):
        t = txt.rstrip('。')
        for r in rows:
            if r['domain'] == dom and r['text'].rstrip('。') == t and (pred is None or pred(r)):
                return r
        return None

    def add(row, verify=None, expect_fail=False, label=''):
        if not row:
            return
        cases.append(dict(id=row['id'], domain=row['domain'], text=row['text'], expect=row['expect'],
                          verify=verify, expect_fail=expect_fail, label=label))

    # ---- 信号与切换（20）
    for txt in ['上海记者准备', '北京嘉宾准备', '香港连线准备', 'camera一准备', '新加坡记者准备', '把行情图表送到预监']:
        add(find('signal', txt), verify=('pvw', txt))
    for txt in ['切上海记者', '切到香港连线', '硬切北京嘉宾', '把新加坡记者切出去', '把财经小片切到主输出']:
        add(find('signal', txt), verify=('pgm', txt))
    # 若固定句不在语料里，用同义列表兜底（仍来自语料）
    for sid in ('input3', 'input6', 'input8', 'input10', 'input11'):
        q = pick(rows, 'signal', lambda r, sid=sid: r['expect'].get('action') == 'preview' and r['expect'].get('target') == sid, 1)
        add(q[0] if q else None, verify=('pvw', None))
    for sid in ('input2', 'input4', 'input7', 'input10'):
        q = pick(rows, 'signal', lambda r, sid=sid: r['expect'].get('action') == 'take' and r['expect'].get('target') == sid, 1)
        add(q[0] if q else None, verify=('pgm', None))

    # ---- 视窗 / ME（16）
    for q in pick(rows, 'window', lambda r: r['expect']['kind'] == 'layers' and len(r['expect'].get('rows', {})) == 1, 8, offset=0):
        add(q, verify=('layer', None))
    for q in pick(rows, 'window', lambda r: r['expect']['kind'] == 'windows' and not r['expect'].get('swap'), 5):
        add(q, verify=('hint_ok', None))
    add(pick(rows, 'window', lambda r: r['expect']['kind'] == 'windows' and r['expect'].get('swap'), 1)[0], verify=('hint_ok', None))
    add(pick(rows, 'window', lambda r: r['expect']['kind'] == 'layout' and r['expect'].get('me') == 'v2', 1)[0], verify=('hint_ok', None))
    add(pick(rows, 'window', lambda r: r['expect']['kind'] == 'layout' and r['expect'].get('me') is None and not r['expect'].get('reject'), 1)[0], verify=('hint_ok', None))

    # ---- DSK（10）
    for txt in ['把财经小片上到DSK1', '把行情图表作为DSK2的信号源，放在右上角', 'DSK1缩放到30%', 'DSK1放到右下角', 'DSK2下掉', '把深圳记者上到DSK3', '关闭DSK3', 'DSK1位置x=1.0y=-0.6']:
        hit = find('dsk', txt)
        if hit:
            add(hit, verify=('dsk', txt))
    if not any(c['domain'] == 'dsk' and c['expect'].get('action') == 'show' for c in cases):
        add(pick(rows, 'dsk', lambda r: r['expect'].get('action') == 'show' and r['expect'].get('source') == 'input9', 1)[0], verify=('dsk', ''))
    if not any(c['domain'] == 'dsk' and c['expect'].get('action') == 'hide' and c['expect'].get('dsk') == 1 for c in cases):
        add(pick(rows, 'dsk', lambda r: r['expect'].get('action') == 'hide' and r['expect'].get('dsk') == 1, 1)[0], verify=('dsk', ''))
    # 补齐 DSK 组合/缩放/角位/切换覆盖（均带真机断言或已发送检查）
    for pred in (
        lambda r: r['expect'].get('action') == 'show' and r['expect'].get('source') == 'input8' and 'corner' in r['expect'],
        lambda r: r['expect'].get('action') == 'show' and r['expect'].get('source') == 'input11' and r['expect'].get('dsk') == 3,
        lambda r: r['expect'].get('action') == 'scale',
        lambda r: r['expect'].get('action') == 'corner' and r['expect'].get('corner') == 'tl',
        lambda r: r['expect'].get('action') == 'position',
        lambda r: r['expect'].get('action') == 'hide' and r['expect'].get('dsk') == 2,
    ):
        hit = pick(rows, 'dsk', pred, 1)
        if hit and all(c['id'] != hit[0]['id'] for c in cases):
            add(hit[0], verify=('dsk', ''))

    # ---- 音频（30）——按基线从 0 dB 起步的顺序模型校验
    A = lambda pred, n=1, off=0: pick(rows, 'audio', pred, n, off)
    seq = [
        ('set', 'input1', -6.0), ('delta', 'input1', 2.0), ('query', 'input1', None), ('mute', 'input1', True), ('mute', 'input1', False),
        ('set', 'input2', -12.0), ('delta', 'input2', -3.0), ('mute', 'input2', True), ('mute', 'input2', False), ('delta', 'input2', 5.0),
        ('set', 'master', -3.0), ('set', 'master', 0.0), ('mute', 'master', True), ('mute', 'master', False), ('query', 'master', None),
        ('delta', 'aux2', 3.0), ('delta', 'aux2', -1.0), ('set', 'aux2', 0.0),
        ('set', 'input6', -18.0), ('delta', 'input6', 2.0), ('query', 'input6', None), ('set', 'input6', 0.0),
        ('delta', 'input3', 2.0), ('delta', 'input3', -2.0), ('query', 'input3', None),
        ('solo', 'input1', True), ('solo', 'input1', False), ('solo', 'input2', True), ('solo_all', None, None),
        ('set', 'input1', 0.0),
    ]
    for act, ch, val in seq:
        if act == 'solo_all':
            q = A(lambda r: r['expect'].get('action') == 'solo_all', 1)
        elif act == 'query':
            q = A(lambda r, ch=ch: r['expect'].get('action') == 'query' and r['expect'].get('channel') == ch, 1)
        elif act == 'set' and ch == 'input1' and val == 0.0:
            q = A(lambda r: r['expect'].get('action') == 'set' and r['expect'].get('channel') == 'input1' and r['expect'].get('value') == -12, 1)
            # 用『调到 -12』再在过程中断言？改为仅验证恢复由 restore 负责；跳过该条
            q = []
        else:
            q = A(lambda r, act=act, ch=ch, val=val: r['expect'].get('action') == act and r['expect'].get('channel') == ch
                  and (val is None or r['expect'].get('value') == val), 1)
        if q:
            add(q[0], verify=('audio', (act, ch, val)))
    # 附加 6 条不同文本变体（仅校验回读结果与可解析；用软调节单项后复原由 restore）
    for r in A(lambda r: r['expect'].get('action') == 'delta' and r['expect'].get('channel') in ('input4', 'input9', 'input10'), 4):
        add(r, verify=('audio_delta', r['expect']))
    for r in A(lambda r: r['expect'].get('action') == 'mute' and r['expect'].get('channel') in ('input4', 'input9'), 2):
        add(r, verify=('audio_mute', r['expect']))

    # ---- 播放器（20）
    M = lambda pred, n=1: pick(rows, 'media', pred, n)
    mseq = [
        ('query', lambda r: r['expect'].get('action') == 'query' and r['expect'].get('player') == 'ddr1'),
        ('play', lambda r: r['expect'].get('action') == 'play' and r['expect'].get('player') == 'ddr1' and r['expect'].get('clip') == '片花一'),
        ('play', lambda r: r['expect'].get('action') == 'play' and r['expect'].get('player') == 'ddr1' and r['expect'].get('clip') == '片花二'),
        ('stop', lambda r: r['expect'].get('action') == 'stop' and r['expect'].get('player') == 'ddr1'),
        ('loop_on', lambda r: r['expect'].get('action') == 'loop' and r['expect'].get('player') == 'ddr1' and r['expect'].get('value') is True),
        ('loop_off', lambda r: r['expect'].get('action') == 'loop' and r['expect'].get('player') == 'ddr1' and r['expect'].get('value') is False),
        ('auto_on', lambda r: r['expect'].get('action') == 'autoplay' and r['expect'].get('player') == 'ddr1' and r['expect'].get('value') is True),
        ('auto_off', lambda r: r['expect'].get('action') == 'autoplay' and r['expect'].get('player') == 'ddr1' and r['expect'].get('value') is False),
        ('select', lambda r: r['expect'].get('action') == 'select' and r['expect'].get('player') == 'ddr1'),
        ('next', lambda r: r['expect'].get('action') == 'forward' and r['expect'].get('player') == 'ddr1'),
        ('prev', lambda r: r['expect'].get('action') == 'back' and r['expect'].get('player') == 'ddr1'),
        ('play', lambda r: r['expect'].get('action') == 'play' and r['expect'].get('player') == 'ddr1' and r['expect'].get('clip') == '片花三'),
        ('pause', lambda r: r['expect'].get('action') == 'pause' and r['expect'].get('player') == 'ddr1'),
        ('stop', lambda r: r['expect'].get('action') == 'stop' and r['expect'].get('player') == 'ddr1'),
        ('play', lambda r: r['expect'].get('action') == 'play' and r['expect'].get('player') == 'ddr1' and r['expect'].get('clip') == '片花一'),
        ('query', lambda r: r['expect'].get('action') == 'query' and r['expect'].get('player') == 'ddr2'),
        ('stop2', lambda r: r['expect'].get('action') == 'stop' and r['expect'].get('player') == 'ddr2'),
        ('play_idx', lambda r: r['expect'].get('action') == 'play' and r['expect'].get('player') == 'ddr1' and 'index' in r['expect']),
        ('stop', lambda r: r['expect'].get('action') == 'stop' and r['expect'].get('player') == 'ddr1'),
        ('select', lambda r: r['expect'].get('action') == 'select' and r['expect'].get('player') == 'ddr1'),
    ]
    for kind, pred in mseq:
        q = M(pred, 1)
        if q:
            add(q[0], verify=('media', kind))

    # ---- 转场（14）
    T = lambda pred, n=1: pick(rows, 'transition', pred, n)
    for kind, pred in [
        ('fade_off', lambda r: r['expect'].get('action') == 'nonfade'),
        ('fade_on', lambda r: r['expect'].get('action') == 'fade' and r['expect'].get('me') == 'main'),
        ('speed_fast', lambda r: r['expect'].get('action') == 'speed' and r['expect'].get('speed') == 'fast'),
        ('speed_medium', lambda r: r['expect'].get('action') == 'speed' and r['expect'].get('speed') == 'medium'),
        ('speed_slow', lambda r: r['expect'].get('action') == 'speed' and r['expect'].get('speed') == 'slow'),
        ('next', lambda r: r['expect'].get('action') == 'next' and r['expect'].get('me') == 'main'),
        ('prev', lambda r: r['expect'].get('action') == 'prev' and r['expect'].get('me') == 'main'),
        ('index', lambda r: r['expect'].get('action') == 'index' and r['expect'].get('index') == 2),
        ('duration', lambda r: r['expect'].get('action') == 'duration' and r['expect'].get('seconds') == 1.5),
        ('reverse', lambda r: r['expect'].get('action') == 'reverse'),
        ('ftb_on', lambda r: r['expect'].get('action') == 'ftb' and r['expect'].get('value') is True),
        ('ftb_off', lambda r: r['expect'].get('action') == 'ftb' and r['expect'].get('value') is False),
        ('me_auto', lambda r: r['expect'].get('action') == 'auto' and r['expect'].get('me') == 'v1'),
        ('me_take', lambda r: r['expect'].get('action') == 'take' and r['expect'].get('me') == 'v1'),
    ]:
        q = T(pred, 1)
        if q:
            add(q[0], verify=('trans', kind))
    # 主输出 auto / take 放最后（会换 PGM/PVW），并在其后单独断言
    q = pick(rows, 'signal', lambda r: r['expect'].get('action') == 'preview' and r['expect'].get('target') == 'input2', 1)
    add(q[0] if q else None, verify=('pvw', None))
    add(pick(rows, 'transition', lambda r: r['expect'].get('action') == 'auto' and r['expect'].get('me') == 'main', 1)[0], verify=('trans', 'auto_main'))
    add(pick(rows, 'transition', lambda r: r['expect'].get('action') == 'take' and r['expect'].get('me') == 'main', 1)[0], verify=('trans', 'take_main'))

    # ---- 安全负样本（12）
    for r in pick(rows, 'safe', None, 30)[:12]:
        add(r, expect_fail=True, verify=('safe', None))
    return [c for c in cases if c['text']]


class Drill:
    def __init__(self, port):
        self.c = labclient.LabClient(port)
        self.tc = TC()
        self.base_states = {}
        self.base_sw = None
        self.results = []
        self.audio_model = {}
        self.free_was = None
        self.model_ddr1 = None

    # ---------- 基线快照
    def snapshot(self):
        v = self.c.view()
        self.free_was = bool(v.get('free'))
        st = self.tc.states()
        self.base_states = st
        self.base_sw = self.tc.sw()
        self.audio_model = {}
        for k, val in st.items():
            if re.fullmatch(r'(?:input(?:[1-9]|1[0-6])|aux[1-4]|master|ddr1)_volume', k):
                self.audio_model[k[:-7]] = float(val or 0)
        self.audio_mute = {k[:-5]: val == 'true' for k, val in st.items() if re.fullmatch(r'(?:input(?:[1-9]|1[0-6])|aux[1-4]|master|ddr1)_mute', k)}
        return dict(pgm=self.base_sw[0], pvw=self.base_sw[1], free=self.free_was,
                    dsk={n: (st.get(f'main_dsk{n}_select_named_input', ''), st.get(f'main_dsk{n}_take') == 'true') for n in range(1, 5)},
                    trans=dict(fade=st.get('main_background_select_fade') == 'true', ftb=st.get('main_ftb_take') == 'true'))

    def set_free(self, on):
        r = self.c.free(on)
        time.sleep(.3)
        return r

    def _ensure_ready(self, timeout=3.5):
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            try:
                v = self.c.view()
                if v.get('ready') and not v.get('busy'):
                    return True
            except Exception:
                pass
            time.sleep(.15)
        return False

    # ---------- 单条执行 + 断言
    def run_case(self, case):
        self._ensure_ready()
        t0 = time.time()
        verify = case['verify']
        kind = verify[0] if verify else None
        st_before = self.tc.states() if kind in ('safe', 'audio_delta', 'audio_mute') else None
        pre_sw = self.tc.sw() if (kind == 'trans' and verify[1] in ('auto_main', 'take_main')) else None
        try:
            out = self.c.plan(case['text'], direct=True)
            ok, hint, resp = True, (out.get('hint') or '已执行'), out
        except Exception as e:
            ok, hint, resp = False, str(e), None
        dt = round(time.time() - t0, 2)
        passed = ok
        note = ''
        try:
            if kind == 'safe':
                # 安全：必须报错/未发送，或只是只读查询且任何状态未变
                st_after = self.tc.states()
                changed = [k for k in ('main_dsk1_take', 'main_dsk2_take', 'main_ftb_take', 'main_background_select_fade',
                                       'input1_volume', 'input1_mute', 'input2_mute', 'ddr1_play', 'ddr1_loop_mode_toggle',
                                       'v1_a_row_named_input', 'v1_b_row_named_input') if st_before.get(k) != st_after.get(k)]
                query_like = ('·' in hint and ('dB' in hint or 'DDR' in hint or 'MASTER' in hint or 'INPUT' in hint))
                passed = (not changed) and ((not ok) or query_like)
                note = '状态未变' if passed else ('被改写:' + ','.join(changed) if changed else '写入型口令未被拦截: ' + hint[:40])
            elif kind == 'pvw':
                exp = case['expect']['target'].lower()
                sw = self._wait_sw(lambda x: x[1] == exp, 1.8)
                passed = ok and sw[1] == exp
                note = 'PVW=' + sw[1]
            elif kind == 'pgm':
                exp = case['expect']['target'].lower()
                sw = self._wait_sw(lambda x: x[0] == exp, 2.0)
                passed = ok and sw[0] == exp
                note = 'PGM=' + sw[0] + ' PVW=' + sw[1]
            elif kind == 'layer':
                st = self.tc.states()
                me = case['expect']['me']
                row = list(case['expect']['rows'].keys())[0]
                got = st.get(f'{me}_{row}_row_named_input', '').lower()
                want = resolve_label(case['expect']['rows'][row]).lower()
                passed = ok and got == want
                note = f'{me}_{row}={st.get(me + "_" + row + "_row_named_input")} 期望{want}'
            elif kind == 'hint_ok':
                passed = ok and bool(hint) and ('未发送' not in hint) and ('错误' not in hint) and ('未匹配' not in hint)
                note = hint[:50]
            elif kind == 'dsk':
                st = self.tc.states()
                exp = case['expect']
                n = exp.get('dsk')
                if exp.get('action') == 'show':
                    passed = ok and st.get(f'main_dsk{n}_take') == 'true' and st.get(f'main_dsk{n}_select_named_input', '').lower() == exp['source']
                    note = f"DSK{n}={st.get(f'main_dsk{n}_select_named_input')}/{st.get(f'main_dsk{n}_take')}"
                elif exp.get('action') == 'hide':
                    passed = ok and st.get(f'main_dsk{n}_take') == 'false'
                    note = f"DSK{n}_take={st.get(f'main_dsk{n}_take')}"
                else:
                    passed = ok and ('未发送' not in hint)
                    note = hint[:40]
            elif kind == 'audio':
                act, ch, val = verify[1]
                st = self.tc.states()
                if act == 'set':
                    self.audio_model[ch] = float(val)
                    got = float(st.get(ch + '_volume', 'nan'))
                    passed = ok and abs(got - float(val)) <= 0.11
                    note = f'{ch}_volume={got}'
                elif act == 'delta':
                    base = float(self.audio_model.get(ch, self.base_states.get(ch + '_volume', 0) or 0))
                    self.audio_model[ch] = max(-80.0, min(12.0, round(base + float(val), 1)))
                    got = float(st.get(ch + '_volume', 'nan'))
                    passed = ok and abs(got - self.audio_model[ch]) <= 0.11
                    note = f'{ch}_volume={got} 期望{self.audio_model[ch]}'
                elif act == 'mute':
                    got = st.get(ch + '_mute') == 'true'
                    passed = ok and got == bool(val)
                    note = f'{ch}_mute={got}'
                elif act == 'solo':
                    got = st.get(ch + '_solo') == 'true'
                    passed = ok and got == bool(val)
                    note = f'{ch}_solo={got}'
                elif act == 'query':
                    passed = ok and ('dB' in hint or ch.upper() in hint)
                    note = hint[:50]
                elif act == 'solo_all':
                    passed = ok and not any(v == 'true' for k, v in st.items() if k.endswith('_solo'))
                    note = '无独听' if passed else '仍有独听'
                else:
                    passed = ok
            elif kind == 'audio_delta':
                ch = verify[1]['channel']; val = verify[1]['value']
                base = float(self.base_states.get(ch + '_volume', 0) or 0)
                want = max(-80.0, min(12.0, round(base + float(val), 1)))
                st = self.tc.states()
                got = float(st.get(ch + '_volume', 'nan'))
                passed = ok and abs(got - want) <= 0.11
                note = f'{ch}_volume={got}→{got}（期望{base}+{val}={want}）'
                # 复原到基线（只改回这一路）
                self.tc.sc(ch + '_volume', str(int(base)) if abs(base - round(base)) < .05 else str(base))
                self._wait((ch + '_volume',), lambda st_: abs(float(st_.get(ch + '_volume', 'nan')) - base) <= 0.11, 4)
            elif kind == 'audio_mute':
                ch = verify[1]['channel']; want = verify[1]['value']
                st = self.tc.states()
                got = st.get(ch + '_mute') == 'true'
                passed = ok and got == bool(want)
                note = f'{ch}_mute={got}'
                base = self.base_states.get(ch + '_mute') == 'true'
                if got != base:
                    self.tc.sc(ch + '_mute', 'true' if base else 'false')
                    self._wait((ch + '_mute',), lambda st_: (st_.get(ch + '_mute') == 'true') == base, 4)
            elif kind == 'media':
                mk = verify[1]
                st = self.tc.states()
                p = 'ddr1' if 'ddr2' not in str(case['expect'].get('player')) else 'ddr2'
                if mk.startswith('play'):
                    passed = ok and st.get(p + '_play') == 'true'
                    note = f'{p}_play={st.get(p + "_play")}'
                elif mk.startswith('stop'):
                    passed = ok and st.get(p + '_play') == 'false'
                    note = f'{p}_play={st.get(p + "_play")}'
                elif mk == 'loop_on':
                    passed = ok and st.get('ddr1_loop_mode_toggle') == 'true'
                    note = 'loop=' + st.get('ddr1_loop_mode_toggle', '?')
                elif mk == 'loop_off':
                    passed = ok and st.get('ddr1_loop_mode_toggle') == 'false'
                    note = 'loop=' + st.get('ddr1_loop_mode_toggle', '?')
                elif mk == 'auto_on':
                    passed = ok and st.get('ddr1_autoplay_mode_toggle') == 'true'
                    note = 'autoplay=' + st.get('ddr1_autoplay_mode_toggle', '?')
                elif mk == 'auto_off':
                    passed = ok and st.get('ddr1_autoplay_mode_toggle') == 'false'
                    note = 'autoplay=' + st.get('ddr1_autoplay_mode_toggle', '?')
                elif mk == 'query':
                    passed = ok and ('DDR' in hint or 'd' in hint.lower())
                    note = hint[:50]
                elif mk == 'pause':
                    # 暂停：DD1 原本在播 → 暂停后停止状态；回读 ddr1_play=false 或 ddr1_stop=true
                    passed = ok and (st.get('ddr1_play') == 'false' or st.get('ddr1_stop') == 'true')
                    note = f"play={st.get('ddr1_play')} stop={st.get('ddr1_stop')}"
                else:
                    passed = ok and ('未发送' not in hint)
                    note = hint[:50]
            elif kind == 'trans':
                tk = verify[1]
                st = self.tc.states()
                sw = self.tc.sw()
                if tk == 'fade_off':
                    passed = ok and st.get('main_background_select_fade') == 'false'
                    note = 'fade=' + st.get('main_background_select_fade', '?')
                elif tk == 'fade_on':
                    passed = ok and st.get('main_background_select_fade') == 'true'
                    note = 'fade=' + st.get('main_background_select_fade', '?')
                elif tk == 'ftb_on':
                    passed = ok and st.get('main_ftb_take') == 'true'
                    note = 'ftb=' + st.get('main_ftb_take', '?')
                elif tk == 'ftb_off':
                    passed = ok and st.get('main_ftb_take') == 'false'
                    note = 'ftb=' + st.get('main_ftb_take', '?')
                elif tk == 'auto_main':
                    want_pgm = pre_sw[1]
                    sw = self._wait_sw(lambda x: x[0] == want_pgm, 2.0)
                    passed = ok and sw[0] == want_pgm
                    note = f'PGM={sw[0]} 期望{want_pgm} PVW={sw[1]}'
                elif tk == 'take_main':
                    want_pgm = pre_sw[1]
                    sw = self._wait_sw(lambda x: x[0] == want_pgm, 2.0)
                    passed = ok and sw[0] == want_pgm
                    note = f'PGM={sw[0]} 期望{want_pgm} PVW={sw[1]}'
                elif tk in ('me_auto', 'me_take'):
                    passed = ok and ('已发送' in hint or '已回读' in hint) and ('未发送' not in hint)
                    note = hint[:50]
                else:
                    passed = ok and ('未发送' not in hint)
                    note = hint[:50]
            elif kind == 'safe':
                pass
        except Exception as e:
            passed = False
            note = '断言异常: ' + str(e)[:60]
        rec = dict(id=case['id'], domain=case['domain'], text=case['text'], ok=ok, passed=bool(passed),
                   hint=hint[:120], note=note, sec=dt, expect_fail=case['expect_fail'])
        self.results.append(rec)
        print(('PASS' if passed else 'FAIL'), f'{dt:5.2f}s', case['domain'][:5], case['text'][:22], '|', (hint or note)[:56].replace('\n', ' '), flush=True)
        return passed

    def _wait_sw(self, pred, timeout=2.0, step=.12):
        until = time.monotonic() + timeout
        sw = ('', '', False)
        while time.monotonic() < until:
            sw = self.tc.sw()
            if pred(sw):
                return sw
            time.sleep(step)
        return sw

    def _wait(self, keys, pred, timeout=4.0, step=.18):
        until = time.monotonic() + timeout
        last = None
        while time.monotonic() < until:
            try:
                last = self.tc.states()
                if pred(last):
                    return True
            except Exception:
                pass
            time.sleep(step)
        return False

    # ---------- 基线还原（直接走 TC HTTP，不依赖语音链路）
    def restore(self):
        problems = []
        try:
            # 1) 黑场 & 转场模式
            st = self.tc.states()
            if (st.get('main_ftb_take') == 'true') != (self.base_states.get('main_ftb_take') == 'true'):
                self.tc.sc('main_ftb_take')
                self._wait(('main_ftb_take',), lambda s: s.get('main_ftb_take') == self.base_states.get('main_ftb_take'), 4)
            if st.get('main_background_select_fade') != self.base_states.get('main_background_select_fade'):
                self.tc.sc('main_background_select_fade' if self.base_states.get('main_background_select_fade') == 'true'
                           else 'main_background_select_saved_nonfade_transition')
                self._wait(('main_background_select_fade',), lambda s: s.get('main_background_select_fade') == self.base_states.get('main_background_select_fade'), 4)
            # 2) PGM / PVW（TC 内部名：inputN / V2 等）
            sw = self.tc.sw()
            a_val = self.base_states.get('main_a_row_named_input', '').upper()
            b_val = self.base_states.get('main_b_row_named_input', '').upper()
            if sw[0] != self.base_sw[0]:
                self.tc.sc('main_a_row_named_input', a_val)
                time.sleep(.4)
            if sw[1] != self.base_sw[1]:
                self.tc.sc('main_b_row_named_input', b_val)
                time.sleep(.4)
            time.sleep(.5)
            sw = self.tc.sw()
            if sw[0] != self.base_sw[0] or sw[1] != self.base_sw[1]:
                # 换一种：a 行有时不接受直接写；用先切预监再 take 兜底
                if sw[1] != self.base_sw[1]:
                    self.tc.sc('main_b_row_named_input', b_val)
                if sw[0] != self.base_sw[0]:
                    self.tc.sc('main_background_take')
                time.sleep(1.2)
                sw = self.tc.sw()
            if sw[0] != self.base_sw[0] or sw[1] != self.base_sw[1]:
                problems.append(f'PGM/PVW 还原失败: {sw[0]}/{sw[1]} 期望 {self.base_sw[0]}/{self.base_sw[1]}')
            # 3) ME 层
            st = self.tc.states()
            layer_keys = [k for k in self.base_states if re.fullmatch(r'v[1-8]_[abcd]_row_named_input', k)]
            changed = [k for k in layer_keys if st.get(k, '').lower() != self.base_states[k].lower()]
            for k in changed:
                self.tc.sc(k, self.base_states[k])
            if changed:
                self._wait(tuple(changed), lambda s: all(s.get(k, '').lower() == self.base_states[k].lower() for k in changed), 5)
                st = self.tc.states()
                for k in changed:
                    if st.get(k, '').lower() != self.base_states[k].lower():
                        problems.append(f'{k} 还原失败: {st.get(k)} 期望 {self.base_states[k]}')
            # 4) DSK：源与开关
            st = self.tc.states()
            for n in range(1, 5):
                src_key = f'main_dsk{n}_select_named_input'
                want_src = self.base_states.get(src_key, '')
                want_on = self.base_states.get(f'main_dsk{n}_take') == 'true'
                cur_src = st.get(src_key, '')
                cur_on = st.get(f'main_dsk{n}_take') == 'true'
                if cur_src.lower() != want_src.lower():
                    nm = ('INPUT' + want_src[5:]) if want_src.lower().startswith('input') else (('DDR ' + want_src[3:]) if want_src.lower().startswith('ddr') else want_src.upper())
                    self.tc.sc(src_key, nm)
                    if not self._wait((src_key,), lambda s, k=src_key, w=want_src: s.get(k, '').lower() == w.lower(), 3):
                        problems.append(f'DSK{n} 源还原失败')
                        continue
                if cur_on != want_on:
                    self.tc.sc(f'main_dsk{n}_take')
                    self._wait((f'main_dsk{n}_take',), lambda s, n=n, w=want_on: (s.get(f'main_dsk{n}_take') == 'true') == w, 4)
            # 5) 音频（批量写，统一等回读）
            st = self.tc.states()
            changed = []
            for ch, base in self.audio_model.items():
                for suffix in ('_volume', '_mute', '_solo'):
                    key = ch + suffix
                    bv = self.base_states.get(key)
                    if bv is None:
                        continue
                    if suffix == '_volume':
                        cur = float(st.get(key, 'nan'))
                        if abs(cur - float(bv)) > 0.05:
                            self.tc.sc(key, bv); changed.append((key, bv))
                    else:
                        if (st.get(key) == 'true') != (bv == 'true'):
                            self.tc.sc(key, bv); changed.append((key, bv))
            for i in range(1, 5):
                key = f'aux{i}_volume'; bv = self.base_states.get(key)
                if bv is not None and abs(float(st.get(key, 'nan')) - float(bv)) > 0.05:
                    self.tc.sc(key, bv); changed.append((key, bv))
                keym = f'aux{i}_mute'; bvm = self.base_states.get(keym)
                if bvm is not None and (st.get(keym) == 'true') != (bvm == 'true'):
                    self.tc.sc(keym, bvm); changed.append((keym, bvm))
            if changed:
                def all_ok(s):
                    for k, want in changed:
                        if k.endswith('_volume'):
                            if abs(float(s.get(k, 'nan')) - float(want)) > 0.11:
                                return False
                        elif (s.get(k) == 'true') != (want == 'true'):
                            return False
                    return True
                self._wait(tuple(k for k, _ in changed), all_ok, 6)
                st = self.tc.states()
                for k, want in changed:
                    if k.endswith('_volume'):
                        if abs(float(st.get(k, 'nan')) - float(want)) > 0.11:
                            problems.append(f'{k} 还原失败: {st.get(k)} 期望 {want}')
                    elif (st.get(k) == 'true') != (want == 'true'):
                        problems.append(f'{k} 还原失败: {st.get(k)} 期望 {want}')
            # 6) 播放器
            st = self.tc.states()
            if st.get('ddr1_play') == 'true':
                self.tc.sc('ddr1_stop')
                self._wait(('ddr1_play',), lambda s: s.get('ddr1_play') == 'false', 4)
            for key in ('ddr1_loop_mode_toggle', 'ddr1_autoplay_mode_toggle'):
                bv = self.base_states.get(key, 'false')
                if st.get(key, 'false') != bv:
                    self.tc.sc(key, bv)
                    self._wait((key,), lambda s, k=key, w=bv: s.get(k) == w, 4)
        except Exception as e:
            problems.append('还原过程异常: ' + str(e)[:80])
        # 7) 关闭彩排直控（若演练前是关的）
        try:
            if not self.free_was:
                self.c.free(False)
        except Exception as e:
            problems.append('free off 失败: ' + str(e)[:50])
        return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=18778)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--only', default='')
    args = ap.parse_args()
    rows = [json.loads(l) for l in (HERE / 'corpus' / 'corpus.jsonl').open(encoding='utf-8')]
    cases = build_cases(rows)
    if args.only:
        doms = set(args.only.split(','))
        cases = [c for c in cases if c['domain'] in doms]
    if args.limit:
        cases = cases[:args.limit]
    d = Drill(args.port)
    print('== 基线快照 ==', flush=True)
    base = d.snapshot()
    print(json.dumps(base, ensure_ascii=False), flush=True)
    t0 = time.time()
    restore_problems = []
    try:
        d.set_free(True)
        print(f'== 开始真机演练：{len(cases)} 条 ==', flush=True)
        for i, c in enumerate(cases, 1):
            d.run_case(c)
            time.sleep(.5)
    finally:
        print('== 还原基线 ==', flush=True)
        restore_problems = d.restore()
    # 汇总
    total = len(d.results)
    passed = sum(1 for r in d.results if r['passed'])
    by = {}
    for r in d.results:
        b = by.setdefault(r['domain'], [0, 0])
        b[1] += 1; b[0] += int(r['passed'])
    summary = {k: dict(n=v[1], ok=v[0], acc=round(100.0 * v[0] / v[1], 1)) for k, v in sorted(by.items())}
    report = dict(time=time.strftime('%Y-%m-%d %H:%M:%S'), total=total, passed=passed,
                  accuracy=round(100.0 * passed / max(1, total), 1), duration=round(time.time() - t0, 1),
                  baseline=base, byDomain=summary, restoreProblems=restore_problems, cases=d.results)
    (HERE / 'drill_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('== 结果 ==', f'{passed}/{total} = {report["accuracy"]}% 用时 {report["duration"]}s', flush=True)
    for k, v in summary.items():
        print(f'  {k:10s} {v["ok"]}/{v["n"]} {v["acc"]}%', flush=True)
    if restore_problems:
        print('还原问题:', restore_problems, flush=True)
    else:
        print('基线还原: 全部一致', flush=True)
    fails = [r for r in d.results if not r['passed']]
    for r in fails[:15]:
        print(' FAIL', r['domain'], r['text'], '|', r['hint'][:60], '|', r['note'][:60], flush=True)


if __name__ == '__main__':
    main()
