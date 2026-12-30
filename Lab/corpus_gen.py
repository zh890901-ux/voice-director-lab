"""生成真实导播口令语料（≥1000 条）并附人工标注期望。

用法: python3 corpus_gen.py  → corpus/corpus.jsonl + corpus/stats.json
每条: {id, domain, group, text, expect, split}
split 按模板组（group）切分 60% dev / 25% reg / 15% blind，避免同模板泄漏到盲测。
expect.kind:
  tc        信号/切换：action(preview/take), target
  layout    窗数模板：me
  layers    ME 层改源：me, rows{k:v}
  windows   双窗整句：me(None=默认), swap
  dsk       DSK：action, dsk, source/corner/scale/x/y
  audio     action, channel, value(可选)
  media     action, player, index/clip(可选)
  transition action, me, index/speed/value(可选)
  schedule  delay, trigger, steps
  rename    channel, field, value
  safe      安全负样本/疑问/否定/条件/多动作（允许拒绝或只读查询，绝不允许写入）
  nlu       ASR 近音等需大模型兜底（不计入本地解析准确率）
"""
import json, random, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'corpus'
rows = []
_seq = 0


def add(domain, group, text, expect):
    global _seq
    _seq += 1
    h = zlib.crc32(group.encode('utf-8')) % 100
    split = 'dev' if h < 60 else ('reg' if h < 85 else 'blind')
    rows.append(dict(id=f'{domain}-{_seq:04d}', domain=domain, group=group, text=text, expect=expect, split=split))


CN = ['零', '一', '二', '三', '四', '五', '六', '七', '八', '九', '十']
FILLER = ['', '请', '帮我', '麻烦', '直接', '马上', '来，', '那个，']
TAIL = ['', '。', '，谢谢']


def fill(i):
    return FILLER[i % len(FILLER)]


# ------------------------------------------------------------------ 信号与切换
SRC = [
    ('input1', ['主持人', 'camera一', '一号机', '输入1', 'cam1']),
    ('input2', ['上海记者', '输入2']),
    ('input3', ['深圳记者', '输入3']),
    ('input4', ['北京嘉宾', '输入4']),
    ('input6', ['香港连线', '输入6']),
    ('input7', ['新加坡记者', '新加坡专家', '输入7']),
    ('input8', ['行情图表', '输入8']),
    ('input9', ['财经小片', '输入9']),
    ('input10', ['远程专家', '输入10']),
    ('input11', ['数据大屏', '输入11']),
    ('input12', ['备用线路', '输入12']),
    ('ddr1', ['DDR1', '播放器1', '播放器一']),
    ('ddr2', ['DDR2', '播放器2', '播放器二']),
]
PREVIEW_T = ['{X}准备', '{X}预备', '{X}准备一下', '请{X}准备', '把{X}送到预监', '把{X}放到预监', '把{X}送预监', '预监{X}', '{X}上预监', '把{X}推到预监']
TAKE_T = ['切{X}', '切到{X}', '硬切{X}', '把{X}切出去', '把{X}切到主输出', '把{X}切上主输出', '把{X}放到主输出', '请切到{X}', '把{X}推到主输出', '马上切{X}']


def gen_signals():
    for sid, names in SRC:
        for X in names:
            for tpl in PREVIEW_T:
                add('signal', 'sig-preview|' + tpl, tpl.format(X=X) + TAIL[len(X) % len(TAIL)],
                    dict(kind='tc', action='preview', target=sid))
            for tpl in TAKE_T:
                add('signal', 'sig-take|' + tpl, tpl.format(X=X) + TAIL[len(X) % len(TAIL)],
                    dict(kind='tc', action='take', target=sid))
    for tpl in ['切预监', '把预监切出去', '切出预监', '硬切当前预监', '预监切出去', '走预监']:
        add('signal', 'sig-take-pvw', tpl, dict(kind='tc', action='take', target='V2'))


# ------------------------------------------------------------------ 视窗 / ME

def gen_windows():
    # 窗数模板（当前登记：ME1 2层 AB、ME2 3层 ABC、ME3 2层 AB）
    for group, me, texts in [
        ('lay-3win', 'v2', ['三视窗准备', '准备三视窗', '三窗准备', '三框准备', '请三视窗准备', '好，三视窗准备', 'ME2三视窗准备', '把三视窗准备好']),
        ('lay-4win', None, ['四视窗准备', '准备四视窗', '四窗准备']),  # 无 4 层模板 → 应明确拒绝
        ('lay-2win', None, ['双视窗准备', '双窗准备', '准备双窗', '把双窗准备好']),
    ]:
        for t in texts:
            add('window', group, t, dict(kind='layout', me=me, reject=(group == 'lay-4win')))
    # ME 层改源
    layer_src = [('上海记者', 'input2'), ('深圳记者', 'input3'), ('北京嘉宾', 'input4'), ('香港连线', 'input6'),
                 ('新加坡记者', 'input7'), ('行情图表', 'input8'), ('财经小片', 'input9'), ('远程专家', 'input10'),
                 ('数据大屏', 'input11'), ('DDR2', 'ddr2'), ('DDR3', 'ddr3'), ('camera一', 'input1')]
    rows_t = ['{me}的{a}通道换成{X}', '{me}的{a}层改成{X}', '{me}{a}通道改为{X}', '把{me}的{a}路换成{X}', '{me}的{a}排设置为{X}', '请把{me}的{a}层换为{X}']
    for i, (X, _sid) in enumerate(layer_src):
        for r, row in enumerate('abcd'):
            me = ['ME1', 'ME2', 'ME3'][(i + r) % 3]
            tpl = rows_t[(i + r * 2) % len(rows_t)]
            text = tpl.format(me=me, a=row, X=X)
            add('window', 'layers|' + row, text, dict(kind='layers', me='v' + me[-1], rows={row: X}))
    for text, me, rr in [
        ('ME1的A通道换成上海记者，B通道换成北京嘉宾', 'v1', {'a': '上海记者', 'b': '北京嘉宾'}),
        ('把ME2的A通道换成DDR2，B通道换成行情图表，C通道换成远程专家', 'v2', {'a': 'DDR2', 'b': '行情图表', 'c': '远程专家'}),
        ('ME3的A路改成北京嘉宾，B路改成香港连线', 'v3', {'a': '北京嘉宾', 'b': '香港连线'}),
        ('ME1的A通道换成深圳记者然后再把B通道换成DDR4', 'v1', {'a': '深圳记者', 'b': 'DDR4'}),
    ]:
        add('window', 'layers-multi', text, dict(kind='layers', me=me, rows=rr))
    # 整句双窗
    for text, me, swap in [
        ('ME1双窗准备，左窗上海记者，右窗北京嘉宾', 'v1', False),
        ('ME1双窗准备，左边上海记者，右边北京嘉宾', 'v1', False),
        ('双窗准备，左边上海记者，右边北京嘉宾', None, False),
        ('ME2双窗准备，左窗camera一，右窗香港连线', 'v2', False),
        ('ME3双窗准备，左窗新加坡记者，右窗远程专家', 'v3', False),
        ('双窗准备，左窗行情图表，右窗数据大屏', None, False),
        ('把ME1双窗准备，左窗换成DDR2，右窗换成DDR3', 'v1', False),
        ('ME1双窗，左侧北京嘉宾，右侧上海记者', 'v1', False),
        ('ME1双窗准备，左窗放财经小片，右窗放行情图表。', 'v1', False),
    ]:
        add('window', 'windows-both' + ('|' + me if me else ''), text, dict(kind='windows', me=me, swap=swap))
    for text, me in [('ME1双窗左右对调', 'v1'), ('ME2双窗左右换位', 'v2'), ('ME1双窗左右互换', 'v1'), ('双窗左右对调', None)]:
        add('window', 'windows-swap', text, dict(kind='windows', me=me, swap=True))
    for text, me, side in [
        ('ME1双窗准备，右窗换成DDR2', 'v1', '右'),
        ('ME2双窗准备，左窗换成上海记者', 'v2', '左'),
        ('右窗换成深圳记者', None, '右'),
    ]:
        add('window', 'windows-one', text, dict(kind='windows', me=me, swap=False, side=side))


# ------------------------------------------------------------------ DSK

DSK_SRC = [('财经小片', 'input9'), ('行情图表', 'input8'), ('数据大屏', 'input11'), ('远程专家', 'input10'),
           ('深圳记者', 'input3'), ('北京嘉宾', 'input4'), ('香港连线', 'input6')]
CORNERS = {'右上角': 'tr', '左上角': 'tl', '右下角': 'br', '左下角': 'bl', '居中': 'c'}


def gen_dsk():
    show_t = ['把{S}上到DSK{n}', '{S}上到DSK{n}', '把{S}放到DSK{n}', '把{S}作为DSK{n}的信号源', '{S}作为DSK{n}的信号源',
              '把{S}送进DSK{n}', '把{S}加到DSK{n}', 'DSK{n}上{S}', 'DSK{n}换到{S}', 'DSK{n}换成{S}', '把{S}上DSK{n}',
              '请把{S}作为DSK{n}的输入源', '{S}放到DSK{n}里面']
    for i, (S, sid) in enumerate(DSK_SRC):
        for j, tpl in enumerate(show_t):
            n = (i + j) % 4 + 1
            add('dsk', 'dsk-show|' + tpl, tpl.format(S=S, n=n) + '。', dict(kind='dsk', action='show', dsk=n, source=sid))
    for i, (S, sid) in enumerate(DSK_SRC[:5]):
        for corner in CORNERS:
            tpl = ['把{S}作为DSK{n}的信号源，放在{C}', '把{S}上到DSK{n}，放到{C}', '把{S}放到DSK{n}放在{C}'][i % 3]
            n = (i + len(corner)) % 4 + 1
            add('dsk', 'dsk-combo|' + tpl, tpl.format(S=S, n=n, C=corner),
                dict(kind='dsk', action='show', dsk=n, source=sid, corner=CORNERS[corner]))
    for n in [1, 2, 3, 4]:
        cn = CN[n]
        for tpl in ['DSK{n}下掉', '关闭DSK{n}', '把DSK{n}关掉', 'DSK{n}撤掉', 'DSK{n}收掉', 'DS{n}下掉', '把DSK{n}取消', 'DSK{cn}下掉', '请把DSK{n}收掉']:
            add('dsk', 'dsk-hide|' + tpl, tpl.format(n=n, cn=cn), dict(kind='dsk', action='hide', dsk=n))
        for tpl, pct in [('DSK{n}缩放到{p}%', 35), ('DSK{n}大小调到{p}%', 30), ('把DSK{n}比例调到{p}%', 40), ('DSK{n}缩放{p}%', 25), ('DSK{n}调到{p}%', 50)]:
            add('dsk', 'dsk-scale|' + tpl, tpl.format(n=n, p=pct), dict(kind='dsk', action='scale', dsk=n, scale=round(pct / 100.0, 4)))
        for corner, key in CORNERS.items():
            for tpl in ['DSK{n}放到{C}', '把DSK{n}移到{C}', 'DSK{n}放{C}', 'DSK{n}{C}']:
                add('dsk', 'dsk-corner|' + tpl, tpl.format(n=n, C=corner), dict(kind='dsk', action='corner', dsk=n, corner=key))
        for x, y in [(1.0, -0.6), (0.5, -0.3), (-0.8, 0.4)]:
            add('dsk', 'dsk-pos', f'DSK{n}位置x={x}y={y}', dict(kind='dsk', action='position', dsk=n, x=x, y=y))
            add('dsk', 'dsk-pos', f'把DSK{n}的坐标设置为{x},{y}', dict(kind='dsk', action='position', dsk=n, x=x, y=y))


# ------------------------------------------------------------------ 音频

AUDIO_SRC = [('主持人', 'input1'), ('上海记者', 'input2'), ('深圳记者', 'input3'), ('北京嘉宾', 'input4'),
             ('香港连线', 'input6'), ('新加坡记者', 'input7'), ('财经小片', 'input9'), ('远程专家', 'input10'),
             ('主输出', 'master'), ('辅助1', 'aux1'), ('辅助2', 'aux2'), ('播放器1', 'ddr1')]


def gen_audio():
    for i, (S, ch) in enumerate(AUDIO_SRC):
        for db in [-12, -6, -3, -18]:
            for tpl in ['{S}音量调到{db}', '把{S}的音量设为{db}分贝', '{S}推子拉到{db}dB', '把{S}调成{db}分贝', '将{S}的声音调到{db}', '{S}音量设为{db}']:
                add('audio', 'audio-set|' + tpl, tpl.format(S=S, db=db), dict(kind='audio', action='set', channel=ch, value=float(db)))
        for db in [1, 2, 3, 5]:
            for tpl in ['{S}音量加{db}分贝', '{S}加{db}dB', '把{S}推高{db}分贝', '提高{S}声音{db}分贝', '{S}声音加{db}分贝']:
                add('audio', 'audio-up|' + tpl, tpl.format(S=S, db=db), dict(kind='audio', action='delta', channel=ch, value=float(db)))
            for tpl in ['{S}音量减{db}分贝', '{S}降{db}dB', '把{S}拉低{db}分贝', '降低{S}声音{db}分贝', '{S}声音收{db}分贝']:
                add('audio', 'audio-down|' + tpl, tpl.format(S=S, db=db), dict(kind='audio', action='delta', channel=ch, value=-float(db)))
        for tpl in ['{S}声音大一点', '{S}声音小一点', '{S}声音太小了', '{S}声音太大了', '{S}大一点', '{S}小一点']:
            val = 2.0 if ('大一点' in tpl or '太小' in tpl) else -2.0
            add('audio', 'audio-soft|' + tpl, tpl.format(S=S), dict(kind='audio', action='delta', channel=ch, value=val))
        for tpl in ['{S}静音', '把{S}静音', '{S}关声', '{S}关掉声音', '请把{S}静音', '{S}闭麦', '{S}停止声音']:
            add('audio', 'audio-mute|' + tpl, tpl.format(S=S), dict(kind='audio', action='mute', channel=ch, value=True))
        for tpl in ['解除{S}静音', '取消{S}静音', '{S}解除静音', '{S}开声', '{S}开麦', '把{S}声音打开', '恢复{S}声音']:
            add('audio', 'audio-unmute|' + tpl, tpl.format(S=S), dict(kind='audio', action='mute', channel=ch, value=False))
        for tpl in ['{S}独听', '{S}单独听', '只听{S}']:
            add('audio', 'audio-solo|' + tpl, tpl.format(S=S), dict(kind='audio', action='solo', channel=ch, value=True))
        for tpl in ['取消{S}独听', '关闭{S}独听', '{S}取消独听']:
            add('audio', 'audio-unsolo|' + tpl, tpl.format(S=S), dict(kind='audio', action='solo', channel=ch, value=False))
        for tpl in ['{S}音量多少', '{S}声音状态', '{S}是不是静音', '{S}静音吗', '{S}有没有声音', '{S}音量多大']:
            add('audio', 'audio-query|' + tpl, tpl.format(S=S), dict(kind='audio', action='query', channel=ch))
    for tpl in ['取消独听', '取消所有独听', '关闭全部独听']:
        add('audio', 'audio-soloall', tpl, dict(kind='audio', action='solo_all'))
    # 负样本
    for tpl in ['把主持人音量调到50', '主持人音量调到-120', '如果上海记者静音', '把主持人音量调到', '把上海记者静音然后下掉DSK1', '主持人音量加10分贝然后切到上海记者']:
        add('audio', 'audio-bad|' + tpl, tpl, dict(kind='safe'))


# ------------------------------------------------------------------ 播放器 / DDR

CLIPS = [('片花一', 'd:\\Media\\Clips\\NewTek (NTSC)\\Clips\\River Bridge.mov'),
         ('片花二', 'd:\\Media\\Clips\\NewTek (NTSC)\\Clips\\River Ducks.mov'),
         ('片花三', 'd:\\Media\\Clips\\NewTek (NTSC)\\Clips\\River Flow.mov')]
PLAYERS = [('播放器1', 'ddr1', '一'), ('播放器2', 'ddr2', '二'), ('播放器3', 'ddr3', '三'), ('播放器4', 'ddr4', '四')]


def gen_media():
    for P, pid, cn in PLAYERS:
        for tpl in ['{P}播放', '{P}起播', '播放{P}', '请{P}播放', '{P}开始播放', '把{P}播放一下']:
            add('media', 'media-play|' + tpl, tpl.format(P=P), dict(kind='media', action='play', player=pid))
        for tpl in ['{P}停止', '{P}停', '停止{P}', '把{P}停掉', '{P}结束播放']:
            add('media', 'media-stop|' + tpl, tpl.format(P=P), dict(kind='media', action='stop', player=pid))
        for tpl in ['{P}暂停', '{P}暂停播放', '暂停{P}']:
            add('media', 'media-pause|' + tpl, tpl.format(P=P), dict(kind='media', action='pause', player=pid))
        for tpl, act in [('{P}下一条', 'forward'), ('{P}下一个', 'forward'), ('{P}上一条', 'back'), ('{P}上一个', 'back')]:
            add('media', 'media-step|' + tpl, tpl.format(P=P), dict(kind='media', action=act, player=pid))
        for tpl, val in [('{P}循环', True), ('开启{P}循环', True), ('{P}自动播放', True), ('打开{P}自动播放', True),
                         ('关闭{P}循环', False), ('{P}取消循环', False), ('关闭{P}自动播放', False), ('{P}取消自动播放', False)]:
            act = 'loop' if '循环' in tpl else 'autoplay'
            add('media', 'media-mode|' + tpl, tpl.format(P=P), dict(kind='media', action=act, player=pid, value=val))
        for n in [1, 2, 3]:
            add('media', 'media-select', f'{P}选第{n}条', dict(kind='media', action='select', player=pid, index=n))
            add('media', 'media-select', f'{P}播放第{n}条', dict(kind='media', action='play', player=pid, index=n))
        for tpl in ['{P}在播放吗', '{P}播放了吗', '{P}状态']:
            add('media', 'media-query|' + tpl, tpl.format(P=P), dict(kind='media', action='query', player=pid))
        for tpl in ['{P}别播放', '如果{P}循环', '{P}暂停吗']:
            add('media', 'media-bad|' + tpl, tpl.format(P=P), dict(kind='safe'))
    for C, path in CLIPS:
        for tpl in ['播放器1播放{C}', '播放器一播放{C}', '播放器1播{C}', '播放播放器1的{C}', '播放器1播放{CC}', '播放器1播{C}。']:
            text = tpl.format(C=C, CC=C.replace('一', '1').replace('二', '2').replace('三', '3') if C[-1] in '一二三' else C)
            add('media', 'media-clip|' + tpl, text, dict(kind='media', action='play', player='ddr1', clip=C))
    for tpl in ['播放器2播放片花一', '播放器3播放片花二', '播放器4播放片花三', '播放器1播放片花四']:
        add('media', 'media-clip-unbound', tpl, dict(kind='safe'))


# ------------------------------------------------------------------ 转场

def gen_trans():
    for tpl, act, extra in [
        ('淡入淡出转场', 'fade', {}), ('选择淡入淡出', 'fade', {}), ('用淡入淡出转场', 'fade', {}), ('淡切', 'fade', {}), ('fade转场', 'fade', {}),
        ('用上次非淡入淡出转场', 'nonfade', {}), ('非淡入淡出转场', 'nonfade', {}), ('上次那个非淡入淡出', 'nonfade', {}),
        ('下一个转场', 'next', {}), ('下一转场', 'next', {}), ('上一个转场', 'prev', {}), ('上一转场', 'prev', {}),
        ('快速转场', 'speed', {'speed': 'fast'}), ('快转', 'speed', {'speed': 'fast'}), ('中速转场', 'speed', {'speed': 'medium'}),
        ('慢速转场', 'speed', {'speed': 'slow'}), ('慢转', 'speed', {'speed': 'slow'}),
        ('自动转场', 'auto', {}), ('做转场', 'auto', {}), ('自动切换', 'auto', {}), ('auto', 'auto', {}), ('执行转场', 'auto', {}),
        ('硬切', 'take', {}), ('take', 'take', {}), ('直切', 'take', {}),
        ('切黑', 'ftb', {'value': True}), ('淡入黑场', 'ftb', {'value': True}), ('进黑场', 'ftb', {'value': True}),
        ('取消切黑', 'ftb', {'value': False}), ('恢复画面', 'ftb', {'value': False}), ('退出黑场', 'ftb', {'value': False}),
        ('反向转场', 'reverse', {}), ('倒放转场', 'reverse', {}),
    ]:
        add('transition', 'trans|' + tpl, tpl, dict(kind='transition', action=act, me='main', **extra))
    for n in [1, 2, 3, 5, 8, 12]:
        add('transition', 'trans-index', f'转场预设{n}', dict(kind='transition', action='index', me='main', index=n))
        add('transition', 'trans-index', f'转场{n}', dict(kind='transition', action='index', me='main', index=n))
        add('transition', 'trans-index', f'用第{n}个转场', dict(kind='transition', action='index', me='main', index=n))
    for sec in [0.5, 1.0, 1.5, 2.0, 3.0]:
        for tpl in ['转场时长{s}秒', '转场时间调到{s}秒', '转场速度设为{s}秒']:
            add('transition', 'trans-dur|' + tpl, tpl.format(s=sec), dict(kind='transition', action='duration', me='main', seconds=sec))
    for me_n in [1, 2, 3]:
        me = f'v{me_n}'
        for tpl, act, extra in [('ME{m}自动转场', 'auto', {}), ('ME{m}硬切', 'take', {}), ('ME{m}淡入淡出转场', 'fade', {}),
                                ('ME{m}用上次非淡入淡出转场', 'nonfade', {}), ('ME{m}下一个转场', 'next', {}), ('ME{m}快速转场', 'speed', {'speed': 'fast'})]:
            add('transition', 'trans-me|' + tpl.replace('{m}', 'N'), tpl.format(m=me_n), dict(kind='transition', action=act, me=me, **extra))
    for tpl in ['自动转场吗', '别硬切', '如果切黑', '先别切黑', '转场预设99', '转场时长50秒', '用淡入淡出吗', '转场预设']:
        add('transition', 'trans-bad|' + tpl, tpl, dict(kind='safe'))


# ------------------------------------------------------------------ 联动 / 延时

SCHED_TRIG = [('上海记者', 'input2'), ('香港连线', 'input6'), ('新加坡记者', 'input7'), ('财经小片', 'input9'), ('远程专家', 'input10'), ('北京嘉宾', 'input4')]
STEPS = ['把财经小片作为DSK1的信号源', 'DSK1下掉', 'DSK1缩放到30%', '上海记者静音', '主持人音量减2分贝', '播放器一播放片花一', '播放器一停止']


def gen_schedule():
    for i, (T, tid) in enumerate(SCHED_TRIG):
        for k, n in enumerate([2, 3, 5, 8]):
            step = STEPS[(i + k) % len(STEPS)]
            tpl = ['切{T}之后过{n}秒，{step}', '切到{T}，然后{n}秒后{step}', '切出{T}之后{n}秒钟，{step}',
                   '切{T}以后过{n}秒{step}', '切出{T}，切出之后{n}秒{step}'][(i + k) % 5]
            add('schedule', 'sched|' + tpl, tpl.format(T=T, n=n, step=step),
                dict(kind='schedule', delay=float(n), trigger=T, trigger_id=tid, steps=1))
        for k, n in enumerate([3, 5]):
            step1, step2 = STEPS[(i + 1) % len(STEPS)], STEPS[(i + 3) % len(STEPS)]
            add('schedule', 'sched-two', f'切{T}之后过{n}秒，{step1}，然后再{step2}',
                dict(kind='schedule', delay=float(n), trigger=T, trigger_id=tid, steps=2))
    for n in [2, 3, 5, 10]:
        for step in ['把DSK1下掉', '上海记者静音', '主持人音量减2分贝', '播放器一停止', 'DSK1缩放到30%']:
            add('schedule', 'timer|' + step, f'{n}秒之后{step}', dict(kind='timer', delay=float(n), steps=1))
            add('schedule', 'timer|' + step, f'过{n}秒，{step}', dict(kind='timer', delay=float(n), steps=1))
    for tpl in ['切上海记者之后', '以后过五秒切上海记者', '五秒切上海记者', '取消所有联动', '取消联动']:
        add('schedule', 'sched-special|' + tpl, tpl, dict(kind='schedule-special', text=tpl))


# ------------------------------------------------------------------ 改名

def gen_rename():
    names = ['上海演播室', '北京演播室', '嘉宾席', '主片头', '备用线路二', '财经短片', '行情大屏']
    for n in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]:
        for j, name in enumerate(names[:4]):
            tpl = ['把输入{n}长名改为{name}', '输入{n}改名为{name}', '把输入{n}命名为{name}', '将输入{n}名称改成{name}'][j % 4]
            add('rename', f'rename-input|g{n % 5}', tpl.format(n=n, name=name), dict(kind='rename', channel=f'input{n}', field='long_name', value=name))
    for n in [1, 2, 3, 4]:
        for tpl, field in [('把DDR{n}短名改成{name}', 'short_name'), ('播放器{n}改名为{name}', 'long_name'), ('把播放器{n}的长名改为{name}', 'long_name')]:
            add('rename', 'rename-ddr', tpl.format(n=n, name='主片头'), dict(kind='rename', channel=f'ddr{n}', field=field, value='主片头'))
    for tpl in ['把输入1改名', '把输入1长名改为切出', '改名']:
        add('rename', 'rename-bad', tpl, dict(kind='safe'))


# ------------------------------------------------------------------ 安全负样本

def gen_safe():
    texts = [
        '切上海记者吗', '先别切北京嘉宾', '不要切香港连线', '切到北京嘉宾了吗', '如果切到上海记者，再切香港连线',
        '切上海记者，不对，切香港连线', '别把主持人静音', '不要关掉DSK1', 'DSK1下掉了吗', '把财经小片上到DSK1了吗',
        '自动转场吗', '先别调主持人音量', '主输出音量是不是很高', '把这个切了', '切过去', '把它下掉',
        '同时把上海记者和北京嘉宾静音', '把上海记者静音然后把香港连线静音', '切香港连线之后五秒', '如果主持人静音呢',
        '请测试一下切上海记者', '试试切到北京嘉宾', '他说把主持人静音', '等下切北京嘉宾', '还是切上海记者吧',
        '不要把主输出静音', '不用切到上海记者', '暂停一下', '声音小一点', '切了没有',
    ]
    for t in texts:
        add('safe', 'safe|' + t[:6], t, dict(kind='safe'))


# ------------------------------------------------------------------ ASR 近音 / 口语噪声（需 NLU 或本地纠错）

def gen_nlu():
    items = [
        ('把财经小编作为DSK1的信号源', 'dsk', '财经小编→财经小片'),
        ('切到新加坡专家', 'tc', '专家/记者 角色互通'),
        ('背双十创准备', 'window', '双十创→双视窗'),
        ('艾美一双窗准备，左窗上海记者，右窗北京嘉宾', 'window', '艾美一→ME1'),
        ('把SHANG海记者静音', 'audio', '拼音混入'),
        ('导播把北京嘉宾切出去', 'tc', '起手词'),
        ('呃那个切到香港连线吧', 'tc', '语气词'),
        ('主持人声音稍微大一点点', 'audio', '委婉口语'),
        ('主输出给我静音掉', 'audio', '口语动词'),
        ('播放器一给我播一下片花一', 'media', '口语动词'),
        ('把大屏数据上到DSK一', 'dsk', '语序倒装'),
        ('ME二上面左边换成财经小编', 'window', '错字+ME口语'),
        ('切完上海记者过五秒把财经小编上到DSK一放右上角', 'schedule', '组合普通话'),
        ('把行情图表推上DSK2右上角', 'dsk', '推上'),
        ('自动转个场', 'transition', '口语'),
        ('上海记者稍微收一点', 'audio', '口语'),
        ('把主持人话筒关一下', 'audio', '话筒指代'),
        ('DDR一播片花一', 'media', '口语'),
        ('三视窗准备，第一格上海记者，第二格北京嘉宾，第三格香港连线', 'window', '格子口语'),
        ('切黑一下再回来', 'transition', '口语'),
    ]
    for t, dom, note in items:
        add('nlu', 'nlu|' + dom, t, dict(kind='nlu', domain=dom, note=note))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    gen_signals(); gen_windows(); gen_dsk(); gen_audio(); gen_media(); gen_trans(); gen_schedule(); gen_rename(); gen_safe(); gen_nlu()
    with (OUT / 'corpus.jsonl').open('w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    stats = {}
    for r in rows:
        stats.setdefault(r['domain'], {}).setdefault(r['split'], 0)
        stats[r['domain']][r['split']] += 1
    total = len(rows)
    (OUT / 'stats.json').write_text(json.dumps(dict(total=total, byDomain=stats), ensure_ascii=False, indent=2), encoding='utf-8')
    print('total', total)
    for d, s in stats.items():
        print(d, sum(s.values()), s)


if __name__ == '__main__':
    main()
