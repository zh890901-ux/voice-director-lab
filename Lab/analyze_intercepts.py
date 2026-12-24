#!/usr/bin/env python3
"""把离线拦截明细归类成可执行的指标：区分「预期安全拦截 / 状态权限 / 能力未接入 / 解析实体 / 回读异常」。

用法:
    cd Lab && ./.venv/bin/python analyze_intercepts.py
    cd Lab && ./.venv/bin/python analyze_intercepts.py --json /tmp/report.json
数据来源：TC2离线拦截明细.csv、results.csv、first-failures.csv（均为 UTF-8-SIG CSV）。
"""
import argparse, csv, json, re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SAFETY = ('两个窗指向同一', '同一层重复', '一次只能修改', '左右窗位重复',
          '疑问、否定、条件', '疑问、条件或否定', '请完整说出', '未改动双窗',
          '不允许', '保持现状', '不能夹带', '仅允许')
STATE = ('只读预演', '请开启', '正在播出', 'Tally', '未登记', '效果槽',
         '窗位', '模板', '未同步', '重名', '未命名', '未匹配真机')
PARSE = ('未匹配支持', '双窗请指定', '信号不唯一', '无法唯一匹配', '请明确单路')
READBACK = ('回读不符', '回读失败', '未获得匹配', '超时', '连接中断')
UNSUPPORTED = ('不支持', '未接入', '未开放')

def classify(row, real=True):
    """返回 (分类, 子原因)。分类：通过 / 安全预期 / 状态权限 / 解析实体 / 能力未接入 / 回读异常 / 其他。"""
    status = row.get('当前结果', '')
    reason = re.sub(r'^ME\d+ · ', '', row.get('当前原因', '') or '')
    group = row.get('组别', '')
    if group == '应当拦截' or any(x in reason for x in SAFETY):
        return '安全预期', reason[:40]
    if status == '只读' or any(x in reason for x in ('只读预演', '请开启', '正在播出', 'Tally')):
        return '状态权限', reason[:40]
    if group == '未接入' or any(x in reason for x in UNSUPPORTED):
        return '能力未接入', reason[:40]
    if status == '回读失败' or any(x in reason for x in READBACK):
        return '回读异常', reason[:40]
    if any(x in reason for x in ('未登记', '登记', '效果槽', '窗位', '模板')):
        return '状态权限', reason[:40]
    if any(x in reason for x in ('未同步', '重名', '未命名', '未匹配真机')):
        return '解析实体', reason[:40]
    if any(x in reason for x in PARSE):
        return '解析实体', reason[:40]
    if status in ('写入', '无需写入'):
        return '通过', ''
    return '其他', reason[:40]

def load(name):
    p = ROOT / name
    if not p.exists():
        return []
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def summarize():
    tc = load('TC2离线拦截明细.csv')
    sim = [r for r in tc if r.get('组别', '').startswith('模拟题')]
    real = [r for r in tc if not r.get('组别', '').startswith('模拟题')]
    real_by_group = defaultdict(Counter)
    real_class = Counter()
    details = []
    for r in real:
        cls, why = classify(r)
        real_by_group[r['组别']][cls] += 1
        real_class[cls] += 1
        details.append(dict(group=r['组别'], text=r['口令'], status=r['当前结果'], kind=cls, reason=why))
    supported = ('原话复测', '预监及改源', '台面条件', '角色映射')
    sup = [r for r in real if r['组别'] in supported]
    sup_cls = Counter(classify(r)[0] for r in sup)
    sim_status = Counter(r['当前结果'] for r in sim)
    real_status = Counter(r['当前结果'] for r in real)

    results = load('results.csv')
    sim_pass = sum(1 for r in results if r.get('检查') == '通过')
    first_fail = load('first-failures.csv')

    return dict(
        source='TC2离线拦截明细.csv',
        tc_rows=len(tc), sim_rows=len(sim), real_rows=len(real),
        tc_raw_status=dict(Counter(r['当前结果'] for r in tc)),
        sim_status=dict(sim_status),
        real_status=dict(real_status),
        real_by_group={k: dict(v) for k, v in real_by_group.items()},
        real_class=dict(real_class),
        supported_scope=dict(rows=len(sup), classes=dict(sup_cls),
                             pass_rate=round(sum(v for k, v in sup_cls.items() if k == '通过') / len(sup) * 100, 1) if sup else None),
        simulation_suite=dict(rows=len(results), passed=sim_pass,
                             rate=round(sim_pass / len(results) * 100, 1) if results else None),
        first_failures_rows=len(first_fail),
        details=details,
    )

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default='')
    a = ap.parse_args()
    rep = summarize()
    details = rep.pop('details')
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.json:
        Path(a.json).write_text(json.dumps(dict(rep, details=details), ensure_ascii=False, indent=2), encoding='utf8')
        print('written', a.json)

if __name__ == '__main__':
    main()
