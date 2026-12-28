import sys,time,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import schedule, server, dsk

class ScheduleParse(unittest.TestCase):
    def test_user_sentence(self):
        p=schedule.parse('一会儿我会切远程专家，切远程专家之后五秒钟，把财经小编上到DSK一里面，然后作为包装上到右上角。')
        self.assertEqual(p['trigger'],'远程专家')
        self.assertEqual(p['delay'],5.0)
        self.assertEqual(p['steps'],['把财经小编上到DSK一里面','作为包装上到右上角'])

    def test_shanghai_reporter_sentence(self):
        p=schedule.parse('一会儿我会切上海记者，然后呢，等我切出上海记者之后，过五秒钟，把财经小片作为DSK一的信号源，放在画面的右上角。')
        self.assertEqual((p['trigger'],p['delay'],p['steps']),('上海记者',5.0,['把财经小片作为DSK一的信号源','放在画面的右上角']))
        p2=schedule.parse('一会儿我会切上海记者，然后切出之后过五秒钟，把财经小片作为DSK一的信号源，放在画面的右上角。')
        self.assertEqual((p2['trigger'],p2['delay']),('上海记者',5.0))
        ctx={'dsk':None}; res=lambda l:'input9' if '财经' in l else 'input2'
        a=dsk.parse(p['steps'][0],res,ctx)
        self.assertEqual((a['action'],a['source'],a['dsk']),('show','input9',1))
        ctx['dsk']=a['dsk']
        b=dsk.parse(p['steps'][1],res,ctx)
        self.assertEqual((b['action'],b['corner'],b['dsk']),( 'corner','tr',1))

    def test_singapore_reporter_anaphora_and_timer(self):
        t='一会儿我会切新加坡记者，然后切出之后，呃，三秒钟之后把行情图表作为 DS 一的信号源，放在画面的右上角。'
        p=schedule.parse(t)
        self.assertEqual((p['trigger'],p['delay'],p['steps']),('新加坡记者',3.0,['把行情图表作为 DS 一的信号源','放在画面的右上角']))
        ctx={'dsk':None};res=lambda l:'input8' if '行情' in l else 'input7'
        a=dsk.parse(p['steps'][0],res,ctx)
        self.assertEqual((a['action'],a['source'],a['dsk']),('show','input8',1))
        ctx['dsk']=1
        b=dsk.parse(p['steps'][1],res,ctx)
        self.assertEqual((b['action'],b['corner']),('corner','tr'))
        tm=schedule.parse_timer('三秒之后把DSK一下掉。')
        self.assertEqual((tm['delay'],tm['steps']),(3.0,['把DSK一下掉']))
        for txt in ('把DSK1下掉','DSK1切掉','把DS一下掉','DS1切掉','关闭DS1'):
            self.assertEqual(dsk.parse(txt,res,{},strict=False),dict(action='hide',dsk=1))

    def test_variants(self):
        p=schedule.parse('切到北京嘉宾后 2.5 秒，切预监')
        self.assertEqual((p['trigger'],p['delay'],p['steps']),('北京嘉宾',2.5,['切预监']))
        p=schedule.parse('切远程专家之后5秒，ME1准备，然后切预监')
        self.assertEqual(p['steps'],['ME1准备','切预监'])
        self.assertIsNone(schedule.parse('三视窗准备'))

    def test_dsk_steps_parsed_with_context(self):
        res=lambda l:'input9' if '财经' in l else 'input10'
        ctx={'dsk':None}
        a=dsk.parse('把财经小编上到DSK一里面',res,ctx)
        self.assertEqual((a['action'],a['dsk'],a['source']),('show',1,'input9'))
        ctx['dsk']=a['dsk']
        b=dsk.parse('作为包装上到右上角',res,ctx)
        self.assertEqual((b['action'],b['dsk'],b['corner']),('corner',1,'tr'))
        c=dsk.parse('DSK1缩放到35%',res,ctx)
        self.assertEqual((c['action'],c['scale']),('scale',0.35))
        self.assertEqual(dsk.parse('关闭DSK1',res,ctx)['action'],'hide')
        ok,_=server._step_support('ME1准备')
        self.assertTrue(ok)

class SchedulerTick(unittest.TestCase):
    def tearDown(self):schedule.clear()
    def test_plain_timer_runs_without_cut(self):
        schedule.clear(); calls=[]
        base=time.monotonic()
        schedule.add('','',0.4,['把DSK1下掉'],trigger_name='延时',exec_steps=['关闭DSK1'],timer=True)
        schedule.tick('input4',base,lambda s:calls.append(s))
        schedule.tick('input4',base+0.5,lambda s:calls.append(s))
        for _ in range(100):
            if calls:break
            time.sleep(.01)
        self.assertEqual(calls,['关闭DSK1'])
        for _ in range(100):
            if schedule.view()[-1]['state']=='done':break
            time.sleep(.01)
        self.assertEqual(schedule.view()[-1]['state'],'done')

    def test_exec_steps_are_used(self):
        schedule.clear(); calls=[]
        schedule.tick('input4',0.0,lambda s:calls.append(s))
        schedule.add('input6','input6',1.0,['把新加坡记者作为 DSK 一的信号源','放在画面的右上角'],
                     trigger_name='香港连线',exec_steps=['input7上到DSK1','DSK1放到右上角'])
        schedule.tick('input6',0.1,lambda s:calls.append(s))
        schedule.tick('input6',1.2,lambda s:calls.append(s))
        for _ in range(100):
            if len(calls)>=2:break
            time.sleep(.01)
        self.assertEqual(calls,['input7上到DSK1','DSK1放到右上角'])
    def test_trigger_then_delay_then_run(self):
        schedule.clear()
        calls=[]
        schedule.tick('input4',0.0,lambda s:calls.append(s))
        job=schedule.add('input10','input10',5.0,['ME1准备'],'远程专家')
        schedule.tick('input4',0.1,lambda s:calls.append(s))
        self.assertEqual(schedule.view()[-1]['state'],'armed')
        schedule.tick('input10',0.2,lambda s:calls.append(s))
        self.assertEqual(schedule.view()[-1]['state'],'waiting')
        schedule.tick('input10',3.0,lambda s:calls.append(s))
        self.assertEqual(calls,[])
        schedule.tick('input10',5.3,lambda s:calls.append(s))
        for _ in range(100):
            if calls:break
            time.sleep(.01)
        self.assertEqual(calls,['ME1准备'])
        for _ in range(100):
            if schedule.view()[-1]['state']=='done':break
            time.sleep(.01)
        last=schedule.view()[-1]
        self.assertEqual(last['state'],'done')
        self.assertTrue(last['results'][0]['ok'])

if __name__=='__main__':unittest.main()
