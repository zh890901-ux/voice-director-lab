"""Explicit local rehearsal templates. Never infer TC effect slots from names."""
import json,re,sys,subprocess,threading
from pathlib import Path
from signals import word
BASE=Path(__file__).resolve().parent/'rehearsal'
lock=threading.Lock()
def registry():
 return json.loads((BASE/'registry.json').read_text(encoding='utf8'))
def parse(text):
 cfg=registry()
 s=word(text).replace('双视窗','双窗').replace('三视窗','3窗').replace('3视窗','3窗')
 m=re.fullmatch(r'(?:请|帮我)?(?:把|将)?me([123])(?:的)?(?:做成|改成|换成|制作|生成|加载|准备|改为)?(?:另1个|1个)?(双窗|3窗|人名条上|人名条撤|上人名条|撤人名条)(?:模板)?(?:准备)?(.*)',s)
 if not m:raise ValueError('请指定 ME1 至 ME3 和双窗、三窗或人名条')
 key='ME'+m[1];layout=cfg['templates'][key];ids=layout['inputs']
 if m[2] in ('双窗','3窗'):
  if (len(ids)==3)!=(m[2]=='3窗'):raise ValueError('ME2 为三窗，ME1 和 ME3 为双窗')
  if m[3]:
   a=re.fullmatch('左(?:侧|边|窗)?(?:是|放)?(.+?)'+('中(?:间|窗)?(?:是|放)?(.+?)' if len(ids)==3 else '')+'右(?:侧|边|窗)?(?:是|放)?(.+)',m[3])
   if not a:raise ValueError('请完整指定各窗信号')
   lookup={word(v):i for i,v in enumerate(cfg['roles'],1)}
   for i in range(1,13):
    for label in ('输入%d','input%d','测试图%d','测试信号%d','%d号机','camera%d','摄像机%d','cam%d'):lookup[label%i]=i
   ids=[lookup.get(x) for x in a.groups()]
   if None in ids or len(set(ids))!=len(ids):raise ValueError('测试图未登记或重复')
 elif m[3]:raise ValueError('一次只调整一组人名条')
 return dict(key=key,inputs=ids,titles='撤' not in m[2],layers=layout['layers'])
def render(text):
 with lock:
  plan=parse(text)
  exe='/usr/local/bin/python3' if sys.platform=='darwin' and Path('/usr/local/bin/python3').exists() else sys.executable
  result=subprocess.run([exe,str(BASE/'compose.py'),json.dumps(plan)],capture_output=True,timeout=4)
  if result.returncode:raise ValueError('测试图生成失败，请检查 Pillow 和字体')
  return plan

def discovered(dev):
 from Director.tricaster import xml
 catalog=xml(dev.request('/v1/dictionary?key=ndi_sources'))
 data={v.strip() for e in catalog.iter() for v in [*e.attrib.values(),e.text or '']}
 names=json.loads((BASE/'sources.json').read_text(encoding='utf8'))
 return {k:v for k,v in names.items() if v in data and v.endswith('(FS-LAB-'+k+')')}

def signal(text):
 m=re.fullmatch(r'(?:把|将)?(?:输入|input|通道)([1-9]|1[012])(?:改成|换成|接|设为|切换到)(?:测试图|测试信号)([1-9]|1[012])?',word(text))
 if not m:raise ValueError('请说“输入二换成测试图三”')
 return int(m[1]),'TX%02d'%int(m[2] or m[1])

def patch(tc,r):
 from urllib.parse import urlencode
 n,key=signal(r['text'])
 with tc.io:
  dev=tc.dev
  if not dev or dev.host!='10.80.39.209':raise ValueError('未连接彩排 TC2')
  if r.get('base') not in ('0','1'):raise ValueError('请在测试图面板核实设备索引起点')
  source=discovered(dev).get(key)
  if not source:raise ValueError('TC2 未发现本机 '+key+'，未改动。请先启动测试图，核对 NDI 网络。')
  lights=dev.lights();state=dev.state()
  with tc.guard:
   tc.tick()
   if not (tc.dev==dev and tc.ready() and not tc.busy and tc.quick and tc.epoch==r['epoch'] and tc.rev==r['rev'] and tc.rows==state and state[2]):raise ValueError('会话变化或未开启预监权限')
   if not lights.get(state[0],[False])[0] or any(lights.get('input'+str(i),[True])[0] for i in range(max(1,n-1),n+2)):
    raise ValueError('目标或相邻端口在播或 Tally 未知，未改动')
   tc.invalidate()
  dev.request('/v1/shortcut?'+urlencode(dict(name='video_set_ip_source',index=n-1+int(r['base']),source_name=source)))
  return 'INPUT%d → %s · 已发起 NDI 选源，请核对多画面，未确认实际图像'% (n,key)
