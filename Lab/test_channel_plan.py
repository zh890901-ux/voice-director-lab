import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import server,channel_plan as cp
from agent import program_config,compile_plan,new
from tc_offline import Replay
from tc_names import Names
from signals import DeviceSignals,show_context
from urllib.parse import parse_qs,urlsplit

class ChannelPlan(unittest.TestCase):
    def test_parse(self):
        for text,target,field,label in [
            ('把输入一长名改为上海记者。','input1','long_name','上海记者'),
            ('DDR1短名改为主片','ddr1','short_name','主片'),
            ('把输入四十四改名为北京','input44','long_name','北京'),
            ('把一号机改名为演播室','ddr1','long_name','演播室')]:
            self.assertEqual(cp.parse_rename(text,{'ddr1':{'short_name':'CAM1'}}),(target,field,label))
        for text in ['输入45改名为深圳','不要把输入一改名为北京','把输入一改名为上海然后切出','输入一改名为输入二','输入一改名为上海？']:
            self.assertRaises(ValueError,cp.parse_rename,text)
    def test_profiles(self):
        st=new()
        cfg=program_config(dict(st['program'],title='特别节目',allocation={'input1':{'name':'北京主场','aliases':'北京现场','note':'左下角标'}}))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'p.json'
            cp.store(path,{'特别节目':cfg,'其他':dict(st['program'],title='其他')},'特别节目')
            all_cfg,active=cp.load_profiles(path,program_config)
            self.assertEqual(all_cfg[active],cfg)
        st['program']=cfg
        self.assertEqual(compile_plan('北京现场准备',st)['state']['pvw'],'H')
        self.assertEqual(show_context(st,[])['信号分配表']['input1']['note'],'左下角标')
        self.assertEqual(DeviceSignals({'input1':{'name':'CAM1'}},server.sources,cfg).resolve('北京现场'),'input1')
    def test_write(self):
        d=Replay('ready');tc=server.Control();tc.dev=d;tc.quick=True
        tc.poll(True);tc.poll()
        raw=d.request
        def request(path):
            if '/shortcut?' in path:
                args=parse_qs(urlsplit(path).query)
                self.assertEqual(args['name'],['input1_long_name'])
                d.data['input1_long_name']=args['value'][0];d.writes.append(path);return b'ok'
            return raw(path)
        d.request=request
        with patch.object(server,'tc',tc),patch.object(server,'names',Names()),patch.object(server,'rename',cp.Rename()):
            def plan():return server.tc_action(dict(op='plan',text='输入一改名为上海记者',epoch=tc.epoch,rev=tc.rev))['rename']
            def apply(t):return server.tc_action(dict(op='renameApply',id=t['id']))
            t=plan();self.assertFalse(d.writes)
            d.data['input1_long_name']='CAM3'
            self.assertRaises(ValueError,apply,t)
            self.assertFalse(d.writes)
            t=plan();apply(t)
            self.assertRaises(ValueError,apply,t)
            self.assertEqual(len(d.writes),1)
            self.assertEqual(d.data['input1_long_name'],'上海记者')
