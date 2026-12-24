import json, unittest
from unittest.mock import patch
import server,live
from agent import compile_plan,new,program_config
from signals import DeviceSignals,show_context
from tc_offline import evaluate,Replay
from tc_names import Names

class Registry(unittest.TestCase):
    def test_shared(self):
        for label in ['一号播放器','播放器一','播放机1','DDR 一']:
            phrase='双视窗准备，左边摄像机一，右边'+label+'。'
            r=compile_plan(phrase,new())
            self.assertEqual(r['state']['me']['M1']['slots'],{'左':'H','右':'DDR1'})
            self.assertEqual(evaluate(phrase)['after'][:2],['input1','ddr1'])
        self.assertEqual(evaluate('ME2准备左上海的嘉宾右一号机','roles')['after'][:2],['input3','input1'])
        self.assertEqual(evaluate('ME2的A通道换一号播放器，B通道换主持人','roles')['after'][:2],['ddr1','input1'])

    def test_dictionary(self):
        st=new()
        st['program']=program_config(dict(title='直播',aliases={'演播区':'H','主播放器':'DDR1'},me='M3',bg='蓝版'))
        self.assertEqual(compile_plan('主播放器准备',st)['state']['pvw'],'DDR1')
        self.assertEqual(compile_plan('双窗左演播区右主播放器',st)['state']['pvw'],'M3')
        d={'input6':{'short_name':'主持人'},'ddr1':{'long_name':'cam1'}}
        a=DeviceSignals(d,server.sources,st['program'])
        self.assertEqual(a.resolve('演播区'),'input6')
        self.assertEqual(a.resolve('摄像机一'),'ddr1')
        self.assertEqual(a.resolve('输入一'),'input1')
        d['input3']={'name':'演播区'}
        with self.assertRaises(ValueError):DeviceSignals(d,server.sources,st['program']).resolve('演播区')

    @patch('live.qwen_api.completion')
    def test_hint(self,call):
        n=Names();dev=Replay('ready')
        dev.data['dsk1_row_named_input']='gfx1'
        table=n.sync(dev)
        d=dict(ready=True,syncError='',signals=DeviceSignals(table,server.sources).rows(),conflicts={},readback=n.snapshot(dev)[1])
        ctx=show_context(new(),server.cues[0],d)
        s='双窗左手边安排摄像机一，右手边安排播放器一'
        call.return_value='input1,ddr1'
        self.assertEqual(live.device_hint(s,ctx,'test','cn'),'双窗左input1右ddr1')
        payload=json.loads(call.call_args.args[0]['messages'][1]['content'])
        self.assertEqual(payload['上下文']['设备']['readback']['dsk1_row_named_input'],'gfx1')
        self.assertIn('包装计划',payload['上下文'])
        for answer in ('input2,ddr1','ddr1,input1','切出','0'):
            call.return_value=answer
            self.assertEqual(live.device_hint(s,ctx,'test','cn'),'')
        call.reset_mock()
        for phrase in ('不要'+s,s+'然后切出',s+'？',s+'再上标题'):
            self.assertFalse(live.device_hint(phrase,ctx,'test','cn'))
        call.assert_not_called()
        self.assertFalse(dev.writes)

    def test_role_follows_camera(self):
        cfg=program_config(dict(title='连线',me='M2',bg='蓝版',routes={'H':'cam1'},aliases={'演播区':'H'}))
        for target in ['input1','ddr1']:
            a=DeviceSignals({target:{'name':'CAM1'}},server.sources,cfg)
            for label in ('主持人','主播','演播区','一号机'):self.assertEqual(a.resolve(label),target)
        for d in ({'input1':{'name':'主持人'}},{'input1':{'name':'CAM1'},'ddr1':{'name':'CAM1'}}):
            with self.assertRaises(ValueError):DeviceSignals(d,server.sources,cfg).resolve('主持人')
