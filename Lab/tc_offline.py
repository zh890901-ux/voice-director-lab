"""Isolated TC2 text replay. No LAN or ASR. Never import this runner in the live server."""
import csv,json,re,sys
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from collections import Counter
from unittest.mock import patch
import server
from Director.tricaster import TriCaster
from tc_names import Names
from http.server import BaseHTTPRequestHandler,HTTPServer

ROOT=Path(__file__).resolve().parent
SCENES={'raw':'昨日配置复原 · 未登记','ready':'ME2 左 A 右 B','reverse':'ME2 左 B 右 A','ac':'ME2 左 A 右 C','live':'ME2 正在播出','tally':'ME2 间接在播','lost':'缺少 ME2 Tally','slot':'效果槽已改变','mix':'ME2 为 Mix 模式','locked':'仅只读','dup':'CAM1 重名','none':'CAM1 未命名','roles':'已命名主持人和上海嘉宾','stale':'写入后无变化','partial':'第二层回读失败','other':'预监在 DDR2'}
class Replay(TriCaster):
    def __init__(self,scene):
        self.host='offline'
        self.port=0
        self.scene=scene
        self.writes=[]
        self.pgm='v2' if scene=='live' else 'v1'
        self.pvw='ddr2' if scene in ('live','other') else 'v2'
        self.data={'input1_long_name':'CAM1' if scene!='none' else 'Input 1','ddr1_long_name':'DDR 1'}
        if scene=='dup':self.data['ddr1_short_name']='cam1'
        if scene=='roles':self.data.update(input1_short_name='主持人',input3_long_name='上海嘉宾')
        for k in ('v1','v2'):
            self.data[k+'_toggle_mix_effect_mode']='false' if k=='v2' and scene=='mix' else 'true'
            self.data[k+'_set_mix_effect_bin_index']='8'
            for row,src in zip('abcd',('ddr1','ddr1','ddr3','ddr4') if k=='v1' else ('input1','ddr1','ddr2','ddr4')):
                self.data[k+'_'+row+'_row_named_input']=src
    def request(self,path):
        q=parse_qs(urlsplit(path).query)
        if path.startswith('/v1/shortcut?'):
            name=q['name'][0];v=q['value'][0]
            self.writes.append(name+'='+v)
            if name=='main_b_row_named_input':self.pvw=v
            elif re.fullmatch('v[12]_[abcd]_row_named_input',name):
                if self.scene!='stale' and not (self.scene=='partial' and len(self.writes)==2):self.data[name]=v
            else:raise AssertionError(name)
            return b'<ok/>'
        key=q['key'][0]
        if key=='switcher':
            return f'<switcher_update main_source="{self.pgm}" preview_source="{self.pvw}"><tbar speed="0" position="0"/></switcher_update>'.encode()
        if key=='tally':
            return ('<tally>'+''.join(f'<column name="{k}" on_pgm="{int(k==self.pgm or (k=="v2" and self.scene=="tally"))}" on_prev="{int(k==self.pvw)}"/>' for k in ['v1','v2','ddr2'] if k!='v2' or self.scene!='lost')+'</tally>').encode()
        assert key=='shortcut_states'
        return ('<states>'+''.join(f'<shortcut_state name="{k}" value="{v}"/>' for k,v in self.data.items())+'</states>').encode()
    def layers(self):
        return [self.data['v2_'+x+'_row_named_input'] for x in 'abcd']

def evaluate(text,scene='ready'):
    assert scene in SCENES
    d=Replay(scene)
    c=server.Control();c.dev=d;c.quick=scene!='locked'
    c.poll(True);c.poll()
    before=d.layers()
    base=(d.pgm,d.pvw)
    def call(op,**kwargs):
        return server.tc_action(dict(op=op,epoch=c.epoch,rev=c.rev,**kwargs))
    # Only in this single-threaded offline executable. No actual adapter is constructed.
    with patch.object(server,'tc',c),patch.object(server,'names',Names()):
        try:
            if scene not in ('raw','mix'):
                call('windows',me='v2',order={'reverse':'ba','ac':'ac'}.get(scene,'ab'))
            if scene=='slot':d.data['v2_set_mix_effect_bin_index']='9'
            result=call('plan',text=text,direct=True)
            msg=result.get('hint') or c.notes[0]
            status='只读' if '只读预演' in msg else '写入' if d.writes else '无需写入'
        except ValueError as exc:
            msg=str(exc)
            status='回读失败' if d.writes else '拦截'
    return dict(scene=SCENES[scene],text=text,status=status,reason=msg,writes=d.writes,before=before,after=d.layers(),main=[*base,d.pgm,d.pvw])

QUOTES=['me1准备，左边一号机，右边ddr1。','双视窗准备，左边一号机，右边ddr1。','ME2准备，左边一号机，右边播放器一。','ME2的A通道改成DDR一，Me2的B通道改成摄像机1。','准备ME2 的a通道换摄像机一，b通道换ddr1。']
CHANGE='ME2准备，左边DDR1，右边一号机'
def cases():
    for s in QUOTES:yield '原话复测','raw',s
    for scene in ['raw','ready','reverse','ac','live','tally','lost','slot','mix','locked','dup','none','stale','partial','other']:
        yield '台面条件',scene,CHANGE
    for x in ['ME2准备','准备ME2','双窗准备','一号机准备','DDR一准备','摄像机一准备','ME2的A通道改成DDR1，B通道改成摄像机一','ME2 A换DDR1 B换CAM1','准备ME2的A通道换摄像机一，B通道换DDR1','ME2的A换成DDR一，B换成输入一','ME2左DDR1右输入一','双视窗左DDR1右一号机','准备双视窗，右边一号机左边DDR一','ME2左边换成DDR1，右边换成一号机','把DDR一放在双视窗左边，然后一号机放在双视窗右边','ME2左窗换成DDR2','ME2右边换成播放器二','双视窗右边改成输入二','左边换成DDR2','右窗换成输入二','双窗左右对调','ME2左右互换','左右换位','ME2双窗准备','ME2右窗换成输入十一','ME2的左边用DDR1，右边用一号机']:
        yield '预监及改源','ready',x
    for scene in ['ready','roles']:
        for s in ['把主持人放在双视窗左边，然后上海的嘉宾放在双视窗的右边。','双视窗准备，左主持人右上海嘉宾','主持人准备']:
            yield '角色映射',scene,s
    for x in ['不要ME2左DDR1右一号机','ME2左DDR1右一号机吗？','ME2左一号机右INPUT1','如果ME2左DDR1右输入一','ME2 A换DDR1 A换输入一','ME2 A换DDR1，ME1 B换输入一','ME2 A换DDR1然后切预监','ME2左边一号机','ME2左DDR1右一号机然后切出去','ME2右窗换成一号机','先别左右对调','左右换位吗','ME2右边换成输入二然后切','ME2左一号机左DDR1']:
        yield '应当拦截','ready',x
    for s in ['双窗换背景为蓝版','ME2左一号机右DDR1再上人名条','ME2准备绿幕抠像','ME2三窗左输入一中输入二右输入三','一号机声音加三分贝','小片切出两秒后上标题']:
        yield '未接入', 'ready',s

def run():
    rows=[]
    for group,scene,t in cases():
        rows.append(dict(group=group,**evaluate(t,scene)))
    for _,group,t,*_ in server.tests:
        rows.append(dict(group='模拟题/'+group,**evaluate(t)))
    for group in dict.fromkeys(r['group'] for r in rows):
        print(group,dict(Counter(r['status'] for r in rows if r['group']==group)))
    return rows
def report(old):
    baseline=json.loads(Path(old).read_text('utf8'))
    rows=run()
    assert len(rows)==len(baseline)
    keys={name:key for key,name in SCENES.items()}
    with (ROOT/'TC2离线拦截明细.csv').open('w',encoding='utf-8-sig',newline='') as file:
        out=csv.writer(file)
        out.writerow(['组别','条件','口令','原结果','原原因','当前结果','当前原因','模拟写入','ME2原ABCD','ME2新ABCD','PGM前 PVW前 PGM后 PVW后'])
        for a,b in zip(baseline,rows):
            assert (a['text'],a['scene'])==(b['text'],b['scene'])
            assert b['main'][0]==b['main'][2]
            out.writerow([b['group'],b['scene'],b['text'],a['status'],a['reason'],b['status'],b['reason'],
                          *[' / '.join(b[k]) for k in ('writes','before','after','main')]])

def load():
    keys={name:key for key,name in SCENES.items()}
    with (ROOT/'TC2离线拦截明细.csv').open(encoding='utf-8-sig') as f:
        it=csv.reader(f);next(it)
        return [dict(group=g,scene=s,key=keys[s],text=t,old=o,status=a,reason=r) for g,s,t,o,_,a,r,*rest in it]
class Local(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,obj,html=False):
        data=obj if html else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header('Content-Type',('text/html' if html else 'application/json')+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path=='/':return self.reply((ROOT/'tc_replay.html').read_bytes(),True)
        if self.path=='/data':return self.reply(dict(scenes=SCENES,tests=load()))
        self.send_error(404)
    def do_POST(self):
        if self.path!='/test' or self.headers.get('Host')!='127.0.0.1:18786' or self.headers.get('Origin')!='http://127.0.0.1:18786':return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<2048:raise ValueError()
            j=json.loads(self.rfile.read(n))
            scene=j['scene'];text=j['text']
            if scene not in SCENES or not isinstance(text,str) or not 0<len(text)<=100:raise ValueError()
        except (ValueError,KeyError,TypeError):return self.send_error(400)
        self.reply(evaluate(text,scene))

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='compare':report(sys.argv[2])
    elif len(sys.argv)==2 and sys.argv[1]=='test':run()
    else:
        with HTTPServer(('127.0.0.1',18786),Local) as http:
            print('http://127.0.0.1:18786/',flush=True)
            http.serve_forever()
