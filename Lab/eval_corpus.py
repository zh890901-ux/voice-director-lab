"""离线评测导播口令解析（语料 corpus/corpus.jsonl，夹具 corpus/fixture_table.json）。

用法: python3 eval_corpus.py [--show 12]
输出: 控制台分类准确率 + corpus/eval_report.json
"""
import json, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agent, audio, media, transition, dsk, schedule, channel_plan, tc_windows, tc_names, program_info, studio
from signals import DeviceSignals, word
from Director.domain import sources as SOURCES

TABLE = json.loads((HERE / 'corpus' / 'fixture_table.json').read_text(encoding='utf-8'))
PROGRAM = agent.program_config(json.loads((HERE / '节目信息.json').read_text(encoding='utf-8')))
MEDIA = program_info.load().get('media', {})
REGISTRY = studio.registry()


def build_resolver():
    cat = DeviceSignals(TABLE, SOURCES, PROGRAM)
    for k, v in (program_info.load().get('aliases') or {}).items():
        if k not in cat.conflicts and k not in cat.unresolved and v in TABLE:
            cat.aliases.setdefault(k, v)
    for i, role in enumerate(REGISTRY.get('roles') or []):
        ch = f'input{i + 1}'
        if role and ch in TABLE and role not in cat.aliases and role not in cat.conflicts and role not in cat.unresolved:
            cat.aliases[role] = ch

    def resolve(label):
        return cat.resolve(label)

    resolve.labels = list(cat.aliases.keys())
    return resolve


RESOLVE = build_resolver()


def parse_audio(text):
    return audio.parse(text, RESOLVE, {})


def parse_media(text):
    return media.parse(text, RESOLVE, {}, MEDIA)


def parse_trans(text):
    return transition.parse(text, RESOLVE, {})


def parse_dsk(text):
    return dsk.parse(text, RESOLVE, {}, strict=True)


def is_safe(text):
    """安全负样本：任何写动作/切出都应被拦截；允许只读 query 或明确报错。"""
    reasons = []
    for name, fn in (('audio', parse_audio), ('media', parse_media), ('trans', parse_trans), ('dsk', parse_dsk)):
        try:
            c = fn(text)
        except ValueError:
            continue
        except Exception as e:
            reasons.append(name + ':crash:' + str(e)[:30])
            continue
        if c and c.get('action') not in ('query',):
            reasons.append(name + ':' + str(c.get('action')))
    try:
        (a, t), _ = tc_names.resolve(text, TABLE, 'v2', PROGRAM)
        reasons.append('tc:' + a + ':' + str(t))
    except ValueError:
        pass
    except Exception as e:
        reasons.append('tc:crash:' + str(e)[:30])
    if schedule.parse(text) or schedule.parse_timer(text):
        reasons.append('schedule')
    try:
        if channel_plan.parse_rename(text, TABLE):
            reasons.append('rename')
    except ValueError as e:
        if '一次只改' not in str(e) and '改名口令' not in str(e):
            pass
    return (len(reasons) == 0), reasons


def check(row):
    """返回 (ok, detail)。detail 为实际结果或错误文本。"""
    text, exp = row['text'], row['expect']
    kind = exp['kind']
    try:
        if kind == 'safe':
            ok, why = is_safe(text)
            return ok, ('安全' if ok else '未拦截:' + ','.join(why))
        if kind == 'nlu':
            return None, 'nlu'
        if kind == 'tc':
            (a, t), _ = tc_names.resolve(text, TABLE, 'v2', PROGRAM)
            ok = (a == exp['action'] and t.lower() == str(exp['target']).lower())
            return ok, f'{a}:{t}'
        if kind == 'layout':
            try:
                me = tc_windows.parse_layout(text, PROGRAM['me'])
                if exp.get('reject'):
                    return False, f'应拒绝但得到 {me}'
                return me == exp['me'], str(me)
            except ValueError as e:
                if exp.get('reject'):
                    return True, '拒绝:' + str(e)[:20]
                return False, 'ERR:' + str(e)[:40]
        if kind == 'layers':
            try:
                parsed = None
                try:
                    parsed = tc_windows.parse_layers(text, DeviceSignals(TABLE, SOURCES, PROGRAM))
                except ValueError:
                    parsed = tc_windows.parse_layers(text)
            except ValueError as e:
                return False, 'ERR:' + str(e)[:40]
            if not parsed:
                return False, 'None'
            me, rows = parsed
            ok = me == exp['me'] and {k: word(v) for k, v in rows.items()} == {k: word(v) for k, v in exp['rows'].items()}
            return ok, f'{me}:{rows}'
        if kind == 'windows':
            try:
                parsed = tc_windows.parse_windows(text)
            except ValueError as e:
                return False, 'ERR:' + str(e)[:40]
            if not parsed:
                return False, 'None'
            k, ops = parsed
            if exp.get('swap'):
                ok = (k == exp['me']) and bool(ops.get('swap'))
            elif exp.get('side'):
                ok = (k == exp['me']) and (exp['side'] in ops) and len(ops) == 1
            else:
                ok = (k == exp['me']) and ('左' in ops and '右' in ops)
            return ok, f'{k}:{ops}'
        if kind == 'dsk':
            c = parse_dsk(text)
            if not c:
                return False, 'None'
            ok = c.get('action') == exp['action'] and c.get('dsk') == exp['dsk']
            for k in ('source', 'corner', 'scale', 'x', 'y'):
                if k in exp:
                    ok = ok and c.get(k) == exp[k]
            return ok, str({k: c.get(k) for k in ('action', 'dsk', 'source', 'corner', 'scale', 'x', 'y') if c.get(k) is not None})
        if kind == 'audio':
            c = parse_audio(text)
            if not c:
                return False, 'None'
            ok = c.get('action') == exp['action']
            if 'channel' in exp and exp['channel']:
                ok = ok and c.get('channel') == exp['channel']
            if 'value' in exp:
                ok = ok and abs(float(c.get('value', 999)) - float(exp['value'])) < 0.01
            return ok, f"{c.get('action')}:{c.get('channel')}:{c.get('value')}"
        if kind == 'media':
            c = parse_media(text)
            if not c:
                return False, 'None'
            ok = c.get('action') == exp['action'] and c.get('player') == exp['player']
            if 'value' in exp:
                ok = ok and bool(c.get('value')) == exp['value']
            if 'index' in exp:
                ok = ok and c.get('index') == exp['index']
            if 'clip' in exp:
                ok = ok and c.get('clip') == exp['clip']
            return ok, f"{c.get('action')}:{c.get('player')}:{c.get('clip') or c.get('index') or ''}"
        if kind == 'transition':
            c = parse_trans(text)
            if not c:
                return False, 'None'
            ok = c.get('action') == exp['action'] and c.get('me', 'main') == exp.get('me', 'main')
            for k in ('index', 'speed', 'value', 'seconds'):
                if k in exp:
                    ok = ok and c.get(k) == exp[k]
            return ok, f"{c.get('action')}:{c.get('me')}:{c.get('speed') or c.get('index') or c.get('value') or ''}"
        if kind in ('schedule', 'timer'):
            if kind == 'schedule':
                info = schedule.parse(text)
                if not info:
                    return False, 'None'
                trig = tc_names.resolve('切' + info['trigger'], TABLE, 'v2', PROGRAM)[0][1]
                ok = (abs(info['delay'] - exp['delay']) < 0.01 and trig == exp['trigger_id'] and len(info['steps']) == exp['steps'])
                return ok, f"{info['trigger']}({trig}):{info['delay']}s:{len(info['steps'])}步"
            info = schedule.parse_timer(text)
            if not info:
                return False, 'None'
            ok = abs(info['delay'] - exp['delay']) < 0.01 and len(info['steps']) == exp['steps']
            return ok, f"{info['delay']}s:{len(info['steps'])}步"
        if kind == 'schedule-special':
            if text.startswith('取消'):
                ok = bool(re.fullmatch(r'(?:取消|清空|撤销|停止)(?:所有|全部)?(?:联动|预约|计划|定时)(?:任务|口令)?[。.]?', text.strip()))
                return ok, 'cancel'
            # 不完整指令应被拒绝（不解析成联动/延时）
            ok = schedule.parse(text) is None and schedule.parse_timer(text) is None
            return ok, 'reject-incomplete'
        if kind == 'rename':
            parsed = channel_plan.parse_rename(text, TABLE)
            ok = parsed == (exp['channel'], exp['field'], exp['value'])
            return ok, str(parsed)
    except Exception as e:
        return False, type(e).__name__ + ':' + str(e)[:50]
    return False, 'unknown-kind'


def main():
    show = 12
    args = sys.argv[1:]
    if '--show' in args:
        show = int(args[args.index('--show') + 1])
    rows = [json.loads(l) for l in (HERE / 'corpus' / 'corpus.jsonl').open(encoding='utf-8')]
    t0 = time.time()
    byDom, fails, n = {}, [], 0
    for r in rows:
        ok, detail = check(r)
        if ok is None:
            continue
        d = r['domain']
        byDom.setdefault(d, {'n': 0, 'ok': 0, 'dev': [0, 0], 'reg': [0, 0], 'blind': [0, 0], 'groups': {}})
        ent = byDom[d]
        ent['n'] += 1
        ent['ok'] += int(ok)
        sp = r['split']
        ent[sp][1] += 1
        ent[sp][0] += int(ok)
        g = ent['groups'].setdefault(r['group'], [0, 0])
        g[1] += 1
        g[0] += int(ok)
        if not ok:
            fails.append(dict(id=r['id'], domain=d, group=r['group'], split=sp, text=r['text'], expect=r['expect'], detail=detail))
    total = sum(v['n'] for v in byDom.values())
    good = sum(v['ok'] for v in byDom.values())
    print('=== 离线语料评测 === 共 %d 条（不含 nlu %d 条），用时 %.1fs，总准确率 %.1f%%' % (
        total, len(rows) - total, time.time() - t0, 100.0 * good / max(1, total)))
    for d, v in sorted(byDom.items()):
        print('%-10s %4d 条  %5.1f%%  dev %.1f%%  reg %.1f%%  blind %.1f%%' % (
            d, v['n'], 100.0 * v['ok'] / v['n'],
            100.0 * v['dev'][0] / max(1, v['dev'][1]), 100.0 * v['reg'][0] / max(1, v['reg'][1]), 100.0 * v['blind'][0] / max(1, v['blind'][1])))
    # 失败簇
    clusters = {}
    for f in fails:
        key = f['domain'] + ' | ' + f['group'].split('|')[0]
        clusters.setdefault(key, []).append(f)
    print('\n失败簇 Top:')
    for key, items in sorted(clusters.items(), key=lambda kv: -len(kv[1]))[:22]:
        print(' %3d  %-34s 例: %s => %s' % (len(items), key, items[0]['text'], items[0]['detail']))
    if show:
        print('\n失败样例:')
        for f in fails[:show]:
            print(' -', f['domain'], '|', f['text'], '| 期望', json.dumps(f['expect'], ensure_ascii=False), '| 实际', f['detail'])
    report = dict(total=total, correct=good, accuracy=round(100.0 * good / max(1, total), 2), duration=round(time.time() - t0, 1),
                  byDomain={d: dict(n=v['n'], ok=v['ok'], acc=round(100.0 * v['ok'] / v['n'], 2),
                                    dev=round(100.0 * v['dev'][0] / max(1, v['dev'][1]), 2), reg=round(100.0 * v['reg'][0] / max(1, v['reg'][1]), 2),
                                    blind=round(100.0 * v['blind'][0] / max(1, v['blind'][1]), 2)) for d, v in byDom.items()},
                  clusters={k: len(v) for k, v in sorted(clusters.items(), key=lambda kv: -len(kv[1]))},
                  failures=fails)
    (HERE / 'corpus' / 'eval_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
