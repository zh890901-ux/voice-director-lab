"""节目单一数据源：/console 总控页、语音热词与解析别名都读这里。

program_info.json:
  name/subtitle   节目名与副标题
  media           DDR 绑定素材 [{name, path}]（片花一/片花二… 可直接被语音口令点播）
  hotwords        extra: 追加热词；disabled: 停用词；replace: 是否完全替换默认可调
  aliases         额外口语别名 {叫法: 角色/通道}（可选，如 {"主持人台": "input1"}）
"""
import json, os, re, time, unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent
INFO_PATH = BASE / 'program_info.json'
MANIFEST_PATH = BASE / 'packaging' / 'manifest.json'

BASE_HINTS = [
    'ME1', 'ME2', 'ME3', '双视窗', '三视窗', '双窗', '三窗', '准备', '预监', '切出', '切预监', '硬切', '自动转场',
    '左边', '右窗', '左窗', '一号机', 'camera一', 'DDR1', '播放器一', '播放器二',
    '音量', '静音', '解除静音', '独听', '推子', '分贝', '主输出', '辅助', '主持人', '记者', '嘉宾', '连线',
    '播放', '停止', '下一条', '上一条', '循环', '自动播放', '片花',
    '淡入淡出', '非淡入淡出', '转场预设', '快速转场', '慢速转场', '切黑', '恢复画面',
    'DSK1', 'DSK2', 'DSK3', 'DSK4', '上到DSK', '下掉', '右上角', '左上角', '右下角', '左下角', '缩放', '标题', '人名条', '角标',
    '财经小片', '行情图表', '香港连线', '北京嘉宾', '上海记者', '深圳记者', '新加坡记者', '远程专家',
]

DEFAULT = {
    'name': '全球市场特别报道',
    'subtitle': '工作日 20:00 · 直播',
    'media': {
        'ddr1': [
            {'name': '片花一', 'path': r'd:\Media\Clips\NewTek (NTSC)\Clips\River Bridge.mov'},
            {'name': '片花二', 'path': r'd:\Media\Clips\NewTek (NTSC)\Clips\River Ducks.mov'},
            {'name': '片花三', 'path': r'd:\Media\Clips\NewTek (NTSC)\Clips\River Flow.mov'},
        ],
        'ddr2': [], 'ddr3': [], 'ddr4': [],
    },
    'hotwords': {'extra': [], 'disabled': []},
    'aliases': {},
}


def _norm_word(w):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', str(w))).strip()


def load():
    try:
        data = json.loads(INFO_PATH.read_text(encoding='utf-8'))
    except Exception:
        data = {}
    info = json.loads(json.dumps(DEFAULT))
    if isinstance(data, dict):
        if isinstance(data.get('name'), str) and data['name'].strip():
            info['name'] = data['name'].strip()[:40]
        if isinstance(data.get('subtitle'), str):
            info['subtitle'] = data['subtitle'].strip()[:80]
        if isinstance(data.get('media'), dict):
            for p in ('ddr1', 'ddr2', 'ddr3', 'ddr4'):
                rows = data['media'].get(p)
                if isinstance(rows, list):
                    clean = []
                    for r in rows:
                        if isinstance(r, dict) and isinstance(r.get('name'), str) and r['name'].strip():
                            clean.append({'name': r['name'].strip()[:24], 'path': str(r.get('path', '')).strip()[:260]})
                    info['media'][p] = clean[:30]
        hw = data.get('hotwords')
        if isinstance(hw, dict):
            ex = [_norm_word(x) for x in hw.get('extra', []) if isinstance(x, str)]
            dis = [_norm_word(x) for x in hw.get('disabled', []) if isinstance(x, str)]
            info['hotwords'] = {'extra': list(dict.fromkeys([x for x in ex if 1 <= len(x) <= 24]))[:120],
                                'disabled': list(dict.fromkeys([x for x in dis if 1 <= len(x) <= 24]))[:200]}
        al = data.get('aliases')
        if isinstance(al, dict):
            info['aliases'] = {k: v for k, v in list(al.items())[:80] if isinstance(k, str) and isinstance(v, str)}
    return info


def save(info):
    if not isinstance(info, dict):
        raise ValueError('数据格式错误')
    name = info.get('name')
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40:
        raise ValueError('节目名需为 1–40 个字')
    sub = info.get('subtitle', '')
    if not isinstance(sub, str) or len(sub) > 80:
        raise ValueError('副标题最多 80 字')
    media = {}
    src_media = info.get('media') or {}
    for p in ('ddr1', 'ddr2', 'ddr3', 'ddr4'):
        rows = src_media.get(p) or []
        if not isinstance(rows, list) or len(rows) > 30:
            raise ValueError('每个播放器最多绑定 30 条素材')
        clean = []
        for r in rows:
            if not isinstance(r, dict):
                raise ValueError('素材条目格式错误')
            n = _norm_word(r.get('name', ''))
            path = str(r.get('path', '')).strip()
            if not n or len(n) > 24:
                raise ValueError('素材名需为 1–24 个字')
            if path and (len(path) > 260 or not re.fullmatch(r'[A-Za-z]:\\[^\r\n]+', path)):
                raise ValueError('素材路径应为 TC 上的 Windows 绝对路径，如 D:\\Media\\...')
            clean.append({'name': n, 'path': path})
        media[p] = clean
    hw = info.get('hotwords') or {}
    extra = [ _norm_word(x) for x in hw.get('extra', []) if isinstance(x, str) and _norm_word(x)]
    dis = [ _norm_word(x) for x in hw.get('disabled', []) if isinstance(x, str) and _norm_word(x)]
    if len(extra) > 120 or len(dis) > 200 or any(len(x) > 24 for x in extra + dis):
        raise ValueError('热词过多或过长（单条最多 24 字）')
    aliases = {}
    for k, v in (info.get('aliases') or {}).items():
        k2 = _norm_word(k)
        if not k2 or len(k2) > 20 or not isinstance(v, str) or not re.fullmatch(r'input\d+|aux\d+|ddr[1-4]|gfx[12]|master', v):
            raise ValueError('别名只能指向 inputN / auxN / DDR1-4 / GFX1-2 / master')
        if k2 not in aliases:
            aliases[k2] = v
    out = {'name': name.strip(), 'subtitle': sub.strip(), 'media': media,
           'hotwords': {'extra': list(dict.fromkeys(extra)), 'disabled': list(dict.fromkeys(dis))},
           'aliases': aliases, 'savedAt': time.strftime('%Y-%m-%d %H:%M:%S')}
    tmp = INFO_PATH.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, INFO_PATH)
    return out


def manifest():
    try:
        return json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))
    except Exception:
        return {'items': [], 'tcDir': ''}


def build_hotwords(info, table=None):
    """返回 (rows, words)。rows=[{w,src,on}]；words=启用词列表（去重、保序）。"""
    rows, seen = [], set()

    def add(w, src):
        w = _norm_word(w)
        if not w or w in seen:
            return
        seen.add(w)
        rows.append({'w': w, 'src': src})

    for w in BASE_HINTS:
        add(w, '指令词')
    for w in re.split(r'[·•\s]+', (info.get('name') or '')):
        if len(w) >= 2:
            add(w, '节目名')
    for fields in (table or {}).values():
        for v in fields.values():
            v = str(v).strip()
            if v:
                add(v, 'TC信号')
    for p, entries in (info.get('media') or {}).items():
        for e in entries:
            add(e.get('name', ''), '播放器')
    man = manifest()
    for it in man.get('items', []):
        add(it.get('seq', ''), '测试素材')
    for k in ('标题', '人名条', '角标', '片花'):
        add(k, '测试素材')
    for e in (info.get('hotwords') or {}).get('extra', []):
        add(e, '手动')
    disabled = set((info.get('hotwords') or {}).get('disabled', []))
    for r in rows:
        r['on'] = r['w'] not in disabled
    words = [r['w'] for r in rows if r['on']]
    return rows, words


def context_text(info, table=None):
    _, words = build_hotwords(info, table)
    shown = words[:140]
    return ('电视导播口令语音识别。当前节目：' + (info.get('name') or '') + '。'
            '常见词与信号名：' + '、'.join(shown) + '。'
            '口令示例：ME1准备、三视窗准备、双视窗准备，左边camera一，右边新加坡的专家、切预监、'
            '上海记者静音、主持人音量减2分贝、主输出静音、播放器一播放片花一、播放器一停止、'
            '自动转场、淡入淡出转场、切黑、把财经小片上到DSK1放右上角。'
            '注意区分“视窗/双视窗/三视窗”和“ME1/ME2/ME3”。')
