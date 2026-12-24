import sys,unittest,threading,json,http.client,time,base64,io,wave
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlparse,parse_qs
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
from domain import Studio,parse
from tricaster import TriCaster,switcher

class Device(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        u=urlparse(self.path);q=parse_qs(u.query);s=self.server
        data='<ok/>'
        if u.path=='/v1/shortcut':
            s.writes.append(q)
            if not s.ignore:
                if q=={'name':['main_background_take']}:s.a,s.b=s.b,s.a
                elif q['name']==['main_b_row_named_input']:s.b=q['value'][0]
        elif q['key']==['tally']:
            data='<tally><column name="input1" on_pgm="true" on_prev="false"/></tally>'
        else:data=f'<switcher_update main_source="{s.a.upper()}" preview_source="{s.b}"><tbar position="{s.pos}" speed="0.000"/></switcher_update>'
        self.send_response(200);self.end_headers();self.wfile.write(data.encode())

class Network(unittest.TestCase):
    def setUp(self):
        s=self.s=ThreadingHTTPServer(('127.0.0.1',0),Device)
        s.a,s.b,s.pos='input1','input2',0;s.writes=[];s.ignore=False
        threading.Thread(target=s.serve_forever,kwargs={'poll_interval':.01},daemon=True).start()
        self.addCleanup(s.server_close);self.addCleanup(s.shutdown)
        c=self.c=app.Control();c.action(dict(op='connect',host='192.168.1.7',port=s.server_port))
        c.dev.host='127.0.0.1'
        c.poll(True);c.poll()
    def arm(self):self.c.action(dict(op='arm',host='127.0.0.1',rev=self.c.rev))
    def plan(self,x):
        self.c.action(dict(op='plan',text=x,rev=self.c.rev))
        return self.c.pending[0]
    def test_readonly(self):
        self.assertEqual(self.c.lights['input1'],[True,False])
        self.assertRaises(ValueError,self.plan,'上海记者准备')
        self.assertFalse(self.s.writes)
    def test_control(self):
        self.arm();p=self.plan('上海记者准备');self.c.confirm(p)
        self.assertRaises(ValueError,self.c.confirm,p)
        self.assertEqual(self.s.b,'input3')
        self.c.poll();self.c.confirm(self.plan('切上海'))
        self.assertEqual(self.s.a,'input3')
        self.assertEqual(len(self.s.writes),2)
    def test_manual(self):
        self.arm();p=self.plan('切预监');self.s.b='input4'
        self.assertRaises(ValueError,self.c.confirm,p)
        self.assertFalse(self.s.writes);self.assertFalse(self.c.arm)
    def test_reject(self):
        self.arm()
        for x in ['切上海','切预监吗','切预监然后上条','上海降三分贝','小片一准备','双窗切稳两秒后上两边姓名条','切一机不对切三机']:
            self.assertRaises(ValueError,self.plan,x)
        self.assertFalse(self.s.writes)
    def test_takeover(self):
        self.arm();p=self.plan('切预监');self.c.action(dict(op='stop'))
        self.assertRaises(ValueError,self.c.confirm,p);self.assertFalse(self.s.writes)
    def test_timeout(self):
        self.arm();self.s.ignore=True
        self.assertRaises(ValueError,self.c.confirm,self.plan('切预监'))
        self.assertEqual(len(self.s.writes),1);self.assertFalse(self.c.arm)
    def test_disconnect(self):
        self.arm();p=self.plan('切预监')
        with patch.object(self.c.dev,'state',side_effect=TimeoutError):self.c.poll()
        self.c.poll();self.c.poll()
        self.assertRaises(ValueError,self.c.confirm,p);self.assertFalse(self.c.arm)
    def test_transition(self):
        self.s.pos=.5;self.c.poll();self.c.poll()
        self.assertRaises(ValueError,self.arm)
    def test_expiry(self):
        self.arm();p=self.plan('切预监')
        with patch.object(app,'clock',return_value=app.clock()+13):
            self.assertRaises(ValueError,self.c.confirm,p)
        self.assertFalse(self.s.writes)

class Logic(unittest.TestCase):
    def test_network(self):
        for ip in ['127.0.0.1','localhost','8.8.8.8','192.168.1.1/x','169.254.1.4']:
            self.assertRaises(ValueError,TriCaster,ip)
        self.assertRaises(ValueError,switcher,b'<html/>')
        self.assertRaises(ValueError,TriCaster('10.0.0.3').write,'preview','x&name=bad')
    def test_window(self):
        s=Studio()
        s.apply(parse('准备双窗左主持人右上海记者',True,''),0)
        self.assertEqual(s.layout,['input1','input3'])
        s.apply(parse('双窗切稳两秒后上两边姓名条',True,''),0)
        s.apply(('take','v1'),1)
        s.tick(2.999);self.assertFalse(s.gfx)
        s.tick(3);self.assertIn('上海记者',s.gfx)
        s.tick(11);self.assertFalse(s.gfx)
    def test_flash(self):
        s=Studio();s.apply(parse('二机切出后过两秒上标题一',True,''),0)
        s.apply(('take','input2'),1);s.apply(('take','input1'),2.99);s.tick(3)
        self.assertIsNone(s.task);self.assertFalse(s.gfx)
    def test_clip(self):
        s=Studio();s.apply(('follow','ddr1'),0);s.apply(('preview','ddr1'),1)
        self.assertFalse(s.sound);s.apply(('take','ddr1'),2)
        self.assertTrue(s.sound);self.assertEqual(s.gfx,'消费观察')
        s.apply(('take','input1'),3);self.assertFalse(s.gfx or s.sound)
    def test_db(self):
        s=Studio()
        for x,v in [('上海声音降三分贝',-15),('上海推子调到负六分贝',-6),('上海再低半个分贝',-6.5)]:
            s.apply(parse(x,True,''),0);self.assertEqual(s.levels['input3'],v)
    def test_asr(self):
        with patch.dict(app.os.environ,DASHSCOPE_API_KEY='fake'),patch('urllib.request.urlopen') as u:
            u.return_value=io.BytesIO(json.dumps({'choices':[{'message':{'content':'切预监'}}]}).encode())
            self.assertEqual(app.transcribe(bytes(32000)),'切预监')
            data=json.loads(u.call_args.args[0].data)['messages'][0]['content'][0]['input_audio']['data']
            with wave.open(io.BytesIO(base64.b64decode(data.split(',')[1]))) as f:
                self.assertEqual((f.getframerate(),f.getnframes()),(16000,16000))
    def test_cues(self):
        self.assertEqual((len(app.CUES),sum(int(c[3]) for c in app.CUES)),(45,5400))
    def test_ui(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.01},daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        def call(path,body,token=app.TOKEN):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port)
            c.request('POST',path,json.dumps(body),{'Origin':'http://127.0.0.1:'+str(server.server_port),'X-Director':token})
            res=c.getresponse();data=json.load(res);c.close();return res.status,data
        with patch.object(app,'control',app.Control()):
            self.assertEqual(call('/action',{},'bad')[0],403)
            s=call('/state',{})[1]
            p=call('/action',dict(op='plan',rev=s['rev'],text='上海准备'))[1]['plan']
            self.assertEqual(call('/action',dict(op='confirm',id=p['id']))[1]['pvw'],'input3')

if __name__=='__main__':unittest.main()
