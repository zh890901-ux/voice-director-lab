"""生成测试包装素材（中文标题、人名条、角标、片花卡）与清单。
用系统 python3 运行（需要 Pillow）:
    python3 gen_assets.py
输出: packaging/manifest.json + packaging/{标题,人名条,角标,片花}/*.png
所有标题类 PNG 为 1920x1080 透明底，可直接作为 DSK 包装叠加；
片花为 1920x1080 不透明卡片，用作 DDR/媒体测试素材。
"""
import json, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent / 'packaging'
TC_DIR = r'D:\Media\Packaging'
FONT_BOLD = '/System/Library/Fonts/STHeiti Medium.ttc'
FONT_REG = '/System/Library/Fonts/STHeiti Light.ttc'
W, H = 1920, 1080

def font(size, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)

TITLES = [
    ('标题01', '全球市场特别报道', 'GLOBAL MARKETS · LIVE'),
    ('标题02', '财经快讯', 'FINANCE EXPRESS'),
    ('标题03', '深度观察', 'IN-DEPTH'),
    ('标题04', '市场连线', 'MARKET LINK'),
    ('标题05', '收盘综述', 'CLOSING BELL'),
    ('标题06', '特别策划', 'SPECIAL REPORT'),
]
NAMES = [
    ('人名条01', '周宁', '主持人'),
    ('人名条02', '林悦', '上海记者'),
    ('人名条03', '陈航', '深圳记者'),
    ('人名条04', '王峥', '北京嘉宾'),
    ('人名条05', '许安', '香港连线'),
    ('人名条06', '何晴', '新加坡记者'),
    ('人名条07', '顾明', '远程专家'),
]
BUGS = [('角标01', 'LIVE'), ('角标02', '直播中'), ('角标03', '财经')]
CLIPS = [
    ('片花01', '开场', 'OPENING · 01'),
    ('片花02', '行情速览', 'MARKET WRAP · 02'),
    ('片花03', '数据看板', 'DATA BOARD · 03'),
    ('片花04', '片尾', 'CLOSING · 04'),
]

def save(img, folder, name):
    d = BASE / folder
    d.mkdir(parents=True, exist_ok=True)
    p = d / (name + '.png')
    img.save(p)
    return p

def rounded(draw, box, r, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)

def make_title(seq, title, sub):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 顶部通栏 + 金色强调线
    rounded(d, (72, 64, 1280, 232), 20, (8, 24, 48, 232))
    d.rectangle((72, 232, 1280, 240), fill=(226, 178, 64, 255))
    d.text((108, 84), title, font=font(86), fill=(255, 255, 255, 255))
    d.text((110, 186), sub, font=font(30, False), fill=(176, 200, 228, 255))
    # 序号角标
    rounded(d, (1300, 64, 1500, 232), 20, (226, 178, 64, 240))
    d.text((1328, 84), '标题', font=font(42), fill=(20, 28, 44, 255))
    d.text((1324, 136), seq[-2:], font=font(64), fill=(20, 28, 44, 255))
    return img

def make_name(seq, person, role):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x, y = 96, 836
    rounded(d, (x, y, x + 760, y + 150), 16, (8, 24, 48, 236))
    d.rectangle((x, y, x + 14, y + 150), fill=(226, 178, 64, 255))
    d.text((x + 48, y + 22), person, font=font(66), fill=(255, 255, 255, 255))
    d.text((x + 50, y + 104), role, font=font(32, False), fill=(176, 200, 228, 255))
    rounded(d, (x + 640, y + 26, x + 748, y + 74), 12, (226, 178, 64, 235))
    d.text((x + 654, y + 34), '人名' + seq[-2:], font=font(26), fill=(20, 28, 44, 255))
    return img

def make_bug(seq, text):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x, y = 1500, 70
    rounded(d, (x, y, x + 330, y + 96), 18, (8, 24, 48, 230))
    d.rectangle((x, y, x + 14, y + 96), fill=(226, 64, 54, 255) if 'LIVE' in text else (226, 178, 64, 255))
    d.text((x + 40, y + 24), text, font=font(46), fill=(255, 255, 255, 255))
    d.text((x + 250, y + 62), '角标' + seq[-2:], font=font(22, False), fill=(176, 200, 228, 255))
    return img

def make_clip(seq, title, sub):
    img = Image.new('RGB', (W, H), (10, 26, 50))
    d = ImageDraw.Draw(img)
    for i in range(0, H, 6):
        t = i / H
        d.line((0, i, W, i), fill=(int(10 + 18 * t), int(26 + 34 * t), int(50 + 60 * t)))
    d.rectangle((90, 90, W - 90, H - 90), outline=(226, 178, 64), width=6)
    d.text((140, 150), '测试片花', font=font(52, False), fill=(226, 178, 64))
    d.text((140, 260), seq, font=font(220), fill=(255, 255, 255))
    d.text((140, 560), title, font=font(140), fill=(255, 255, 255))
    d.text((144, 740), sub, font=font(56, False), fill=(176, 200, 228))
    d.text((144, 880), 'DDR 测试素材 · 1920×1080', font=font(34, False), fill=(120, 150, 190))
    return img

def main():
    BASE.mkdir(parents=True, exist_ok=True)
    items = []
    def add(kind, seq, label, img, folder, fname):
        p = save(img, folder, fname)
        tcpath = TC_DIR + '\\' + folder + '\\' + fname + '.png'
        items.append(dict(kind=kind, seq=seq, name=label, file=str(p.relative_to(BASE)), tcPath=tcpath, w=W, h=H))
    for seq, title, sub in TITLES:
        add('标题', seq, title, make_title(seq, title, sub), '标题', seq + '_' + title)
    for seq, person, role in NAMES:
        add('人名条', seq, person + '·' + role, make_name(seq, person, role), '人名条', seq + '_' + person + '_' + role)
    for seq, text in BUGS:
        add('角标', seq, text, make_bug(seq, text), '角标', seq + '_' + text)
    for seq, title, sub in CLIPS:
        add('片花', seq, title, make_clip(seq, title, sub), '片花', seq + '_' + title)
    manifest = dict(tcDir=TC_DIR, generated='gen_assets.py', count=len(items),
                    note='透明底标题类可直接走 DSK 包装；片花卡为 DDR 测试素材。放到 TC 的 D:\\Media\\Packaging\\ 后，在 /console 里绑定。',
                    items=items)
    (BASE / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print('generated', len(items), 'assets ->', BASE)

if __name__ == '__main__':
    main()
