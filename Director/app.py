import base64,csv,io,json,os,secrets,threading,time,wave,webbrowser,urllib.request,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from collections import deque
if __package__:
    from .domain import ROOT,Studio,parse,describe,sources,label
    from .tricaster import TriCaster
else:
    from domain import ROOT,Studio,parse,describe,sources,label
    from tricaster import TriCaster

clock=time.monotonic
TOKEN=secrets.token_hex(24)
with (ROOT/'rundown.csv').open(encoding='utf-8-sig') as f:CUES=list(csv.reader(f))[1:]

def transcribe(raw):
    key=os.environ.get('DASHSCOPE_API_KEY','').strip()
    if not key:raise ValueError('请先配置千问密钥')
    if not 4800<=len(raw)<=480000 or len(raw)%2:raise ValueError('按住讲话 0.2 至 15 秒')
    buf=io.BytesIO()
    with wave.open(buf,'wb') as f:
        f.setparams((1,2,16000,0,'NONE',''));f.writeframes(raw)
    url='data:audio/wav;base64,'+base64.b64encode(buf.getvalue()).decode()
    body={'model':'qwen3-asr-flash','stream':False,'messages':[{'role':'user','content':[{'type':'input_audio','input_audio':{'data':url}}]}],'asr_options':{'language':'zh','enable_itn':False}}
    host='dashscope-intl.aliyuncs.com' if os.getenv('TC_REGION')=='intl' else 'dashscope.aliyuncs.com'
    req=urllib.request.Request('https://'+host+'/compatible-mode/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+key})
    try:
        with urllib.request.urlopen(req,timeout=10) as response:
            value=json.load(response)['choices'][0]['message']['content']
            if not isinstance(value,str) or not value.strip():raise ValueError
            return value.strip()[:250]
    except urllib.error.HTTPError as e:raise ValueError('千问 HTTP '+str(e.code)+'，核对密钥、地域、模型额度')
    except Exception:raise ValueError('未收到有效转写，请检查外网、证书或改用文字')

class Control:
    def __init__(self):
        self.guard=threading.RLock()
        self.io=threading.Lock()
        self.notes=deque(maxlen=60)
        self.read_failures=0
        self.sim=Studio();self.dev=None;self.rev=0;self.epoch=0
        self.pending=None;self.arm=0;self.rows=self.sim.rows;self.lights={}
        self.preview_only=True;self.quick=False;self.free=False;self.updated=0;self.err='';self.same=0;self.busy=False
        self.log('模拟台已就绪，未连接设备')
    def log(self,s):
        self.notes.appendleft(time.strftime('%H:%M:%S')+'  '+s)
    def invalidate(self):
        self.rev+=1;self.pending=None
    def stop(self):
        self.quick=False;self.free=False;self.arm=0;self.epoch+=1;self.invalidate()
        if not self.dev:self.sim.clear()
    def fault(self,s):
        self.stop();self.same=0;self.err=s;self.lights={}
        self.log(s)
    def update(self,rows):
        if rows!=self.rows:
            self.invalidate();self.same=0
        self.rows=rows;self.updated=clock();self.same+=1;self.err=''
    def tick(self):
        with self.guard:
            if not self.dev:
                self.sim.tick(clock())
            if self.arm and clock()>=self.arm:
                self.stop();self.log('彩排授权到期，已锁定')
            if self.dev and self.arm and clock()-self.updated>1.5:
                self.fault('未获得新快照，彩排已锁定')
            if self.pending and self.pending[2]<clock():self.pending=None
    def fresh(self):
        return not self.dev or (not self.err and clock()-self.updated<1.5 and self.rows[2])
    def ready(self):
        return not self.dev or (self.fresh() and self.same>=2)
    def poll(self,lights=False):
        if not self.io.acquire(False):return
        try:
            with self.guard:d,e=self.dev,self.epoch
            if not d:return
            try:
                rows=d.state()
                with self.guard:
                    if d==self.dev and e==self.epoch:
                        if self.read_failures:
                            self.log('TC2 重新收到状态，等待稳定 · 仅只读')
                        self.read_failures=0
                        self.update(rows)
                if lights:
                    try:v=d.lights()
                    except Exception:v={}
                    with self.guard:
                        if d==self.dev and e==self.epoch:self.lights=v
            except Exception as ex:
                with self.guard:
                    if d==self.dev and e==self.epoch:
                        self.read_failures+=1
                        reason=str(ex)[:110] or type(ex).__name__
                        msg='读取失败，已锁定 · '+reason
                        if not self.err:
                            self.fault(msg)
                            if hasattr(d,'windows'):d.windows.clear()
                        elif self.err.startswith('读取失败'):
                            self.err=msg
        finally:self.io.release()
    def view(self):
        with self.guard:
            self.tick()
            p=self.pending;sim=not self.dev
            return dict(mode='SIM' if sim else 'REHEARSAL' if self.arm else 'READ ONLY',
              addr='' if sim else f'{self.dev.host}:{self.dev.port}',epoch=self.epoch,rev=self.rev,
              preview_only=self.preview_only,armed=max(0,int(self.arm-clock())),free=self.free,ready=self.ready(),error=self.err,busy=self.busy,
              pgm=self.rows[0],pvw=self.rows[1],lights=self.lights,history=list(self.notes),
              plan=None if not p else dict(id=p[0],name=describe(p[1]),left=round(p[2]-clock(),1)),
              task=self.sim.task if sim else None,layout=self.sim.layout if sim else [],
              gfx=self.sim.gfx if sim else '',sound=self.sim.sound if sim else False,
              levels=self.sim.levels if sim else {},now=clock())
    def action(self,r):
        op=r.get('op')
        if op=='confirm':return self.confirm(r['id'])
        with self.guard:
            self.tick()
            if op=='stop':
                self.stop();self.log('人工接管 · 已清除待发动作，已发送动作请核台');return
            if self.busy:raise ValueError('正在核验上一个动作')
            if op=='connect':
                d=TriCaster(r['host'],int(r['port']))
                self.stop();self.read_failures=0;self.dev=d;self.rows=('','',False);self.same=0;self.err='';self.lights={}
                self.log('请求只读连接 '+d.host);return
            if op=='sim':
                self.stop();self.dev=None;self.sim=Studio();self.rows=self.sim.rows;self.err='';self.lights={}
                self.log('已返回独立模拟台');return
            if op=='cancel':self.pending=None;return
            if op=='free':
                if not self.dev or not self.ready() or self.busy:raise ValueError('请先连接设备并等待稳定回读')
                self.free=bool(r.get('on'));self.pending=None
                self.log('彩排直控'+('已开启 · 明确口令可直接切出并修改主输出与在播 ME' if self.free else '已关闭 · 恢复演出保护'))
                return
            if r.get('rev')!=self.rev:raise ValueError('设备状态已变化，请核对后重试')
            if op=='arm':
                if not self.dev or not self.ready() or r['host']!=self.dev.host:raise ValueError('请核对 IP、读回和转场状态')
                self.stop();self.preview_only=r.get('scope','both')!='both'
                self.arm=clock()+120
                self.log('彩排授权 120 秒 · '+('仅预监' if self.preview_only else '预监和背景硬切'));return
            if op!='plan':raise ValueError('未知操作')
            self.pending=None
            a=parse(r['text'][:250],not self.dev,self.rows[1])
            if a[0]=='stop':self.stop();self.log('人工接管');return
            if a[0]=='status':self.log('PGM '+self.rows[0]+' · PVW '+self.rows[1]);return
            if self.dev and (not self.arm or not self.ready()):raise ValueError('设备未授权或状态尚未稳定')
            if self.dev and self.preview_only and a[0]=='take':raise ValueError('仅预监模式禁止切出')
            if a[0]=='take' and (a[1]!=self.rows[1] or a[1]==self.rows[0] or a[1] not in sources):
                raise ValueError('只允许切出当前预监，请先准备目标信号')
            if a[0]=='preview' and a[1]==self.rows[1]:raise ValueError('该信号已在预监')
            self.pending=(secrets.token_hex(12),a,clock()+12,self.rows,self.epoch)
    def preview_now(self,target,epoch,rev):
        with self.guard:
            self.tick()
            ok=self.fresh() if self.free else self.ready()
            if not self.dev or not (self.quick or self.arm or self.free) or self.busy or not ok or self.epoch!=epoch or self.rev!=rev or target not in sources:
                raise ValueError('台面或权限已变化，未发送')
            self.pending=None
            if self.rows[1]==target:return False
            ident=secrets.token_hex(12)
            self.pending=(ident,('preview',target),clock()+2,self.rows,self.epoch)
        self.confirm(ident,immediate=True)
        return True
    def take_now(self,target,epoch,rev,verified=False):
        with self.guard:
            self.tick()
            if not self.dev or not self.free or self.busy or not (self.ready() or self.fresh()) or self.epoch!=epoch or self.rev!=rev or target not in sources:
                raise ValueError('彩排直控未开启或台面已变化，未切出')
            self.pending=None
            if target!=self.rows[1]:raise ValueError('目标与当前预监不一致，请先预监')
            if target==self.rows[0]:raise ValueError('目标已在主输出')
            ident=secrets.token_hex(12)
            self.pending=(ident,('take',target),clock()+2,self.rows,self.epoch)
        self.confirm(ident,immediate=True)
        return True
    def cut_now(self,target,epoch,rev):
        with self.guard:
            self.tick()
            if not self.dev or not self.free or self.busy or not (self.ready() or self.fresh()) or self.epoch!=epoch or self.rev!=rev or target not in sources:
                raise ValueError('彩排直控未开启或台面已变化，未切出')
            on_air=self.rows[0]
        if target==on_air:raise ValueError('目标已在主输出')
        staged=False
        if target!=self.rows[1]:
            self.preview_now(target,epoch,rev);staged=True
            with self.guard:epoch,rev=self.epoch,self.rev
        self.take_now(target,epoch,rev,verified=staged)
        return staged
    def confirm(self,ident,immediate=False):
        with self.guard:
            self.tick();p=self.pending
            if self.busy or not p or ident!=p[0]:raise ValueError('计划已失效，请重新准备')
            self.pending=None
            _,a,deadline,rows,e=p
            if not self.dev:
                self.sim.apply(a,clock());self.update(self.sim.rows);self.invalidate();self.log(describe(a));return
            fast=immediate and (self.free or (a[0]=='preview' and self.quick))
            if not (self.ready() or (fast and self.free and self.fresh())) or not (fast or self.arm):raise ValueError('状态过期，禁止写入')
            d=self.dev;self.busy=True
        sent=False
        try:
            with self.io:
                before=d.state()
                with self.guard:
                    if (a[0]=='take' and self.preview_only and not self.free) or before!=rows or e!=self.epoch or clock()>=(deadline if fast else min(deadline,self.arm)) or not before[2]:
                        raise ValueError('执行前画面或授权变化')
                    self.invalidate()
                    sent=True
                d.write(a[0],a[1] if a[0]=='preview' else '')
                expected=(rows[0],a[1],True) if a[0]=='preview' else (a[1],rows[0],True)
                for _ in range(7):
                    time.sleep(.07);result=d.state()
                    if result==expected:
                        with self.guard:
                            self.update(result);self.log('已回读 · '+(('预监 '+a[1].upper()) if a[0]=='preview' else '切出 '+a[1].upper()))
                        return
                    if result!=before and result[2]:break
                raise ValueError('未获得匹配的设备回读')
        except Exception as ex:
            msg=('已尝试发送，结果不确定，禁止重发' if sent else '未发送')+' · '+str(ex)[:100]
            with self.guard:self.fault(msg)
            raise ValueError(msg)
        finally:
            with self.guard:self.busy=False

control=Control()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,value,status=200):
        html=isinstance(value,str)
        data=value.encode() if html else json.dumps(value,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',('text/html' if html else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def allowed(self):
        return self.headers.get('Host')=='127.0.0.1:'+str(self.server.server_port)
    def do_GET(self):
        if not self.allowed() or self.path!='/':return self.reply({},404)
        self.reply((ROOT/'index.html').read_text('utf8').replace('TOKEN_HERE',TOKEN))
    def do_POST(self):
        if not self.allowed() or self.headers.get('X-Director')!=TOKEN or self.headers.get('Origin')!='http://'+self.headers['Host']:
            return self.reply({},403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<=n<=480000:raise ValueError('内容过长')
            data=self.rfile.read(n)
            if self.path=='/asr':return self.reply(dict(text=transcribe(data)))
            if self.path=='/init':return self.reply(dict(sources=sources,cues=CUES,asr=bool(os.getenv('DASHSCOPE_API_KEY'))))
            if self.path=='/action':control.action(json.loads(data))
            elif self.path!='/state':return self.reply({},404)
            self.reply(control.view())
        except (ValueError,TypeError,KeyError,AttributeError) as ex:self.reply({'message':str(ex)},400)

def run():
    def worker():
        i=0
        while True:
            control.poll(i%5==0);i+=1;time.sleep(.20)
    def timers():
        while True:control.tick();time.sleep(.02)
    for f in (worker,timers):threading.Thread(target=f,daemon=True).start()
    with ThreadingHTTPServer(('127.0.0.1',int(os.getenv('TC_PORT','8765'))),Handler) as srv:
        url='http://127.0.0.1:'+str(srv.server_port)+'/'
        print('Director | '+url,flush=True)
        if not os.getenv('TC_NO_OPEN'):webbrowser.open(url)
        try:srv.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':
    import sys
    if '--voice' in sys.argv and not os.getenv('DASHSCOPE_API_KEY'):
        from getpass import getpass
        os.environ['DASHSCOPE_API_KEY']=getpass('DashScope API key (Enter for text only): ').strip()
    run()
