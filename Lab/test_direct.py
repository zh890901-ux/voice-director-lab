import unittest
from unittest.mock import patch
import server
from Director.app import Control


class DirectMode(unittest.TestCase):
    def setUp(self):
        c=Control()
        scope=patch.object(server,'tc',c)
        scope.start()
        self.addCleanup(scope.stop)
        sleep=patch('server.time.sleep',lambda s:None)
        sleep.start()
        self.addCleanup(sleep.stop)
        self.c=c
        self.run_cmd('connect',host='192.168.1.7',port=80)
        self.rows=('input1','input3',True)
        self.writes=[]
        self.xml=b'<shortcut_states><shortcut_state name="input1_long_name" value="cam1"/><shortcut_state name="input2_long_name" value="CAM2"/></shortcut_states>'
        c.dev.request=lambda path:self.xml
        c.dev.state=lambda:self.rows
        c.dev.lights=lambda:{'input1':[True,False]}
        def write(action,value):
            self.writes.append((action,value))
            self.rows=(self.rows[0],value,True) if action=='preview' else (self.rows[1],self.rows[0],True)
        c.dev.write=write
        c.poll(True);c.poll()

    def run_cmd(self,op,**kw):
        return server.tc_action(dict(op=op,epoch=self.c.epoch,rev=self.c.rev,**kw))

    def test_free_toggle_and_stop_clears(self):
        self.assertTrue(self.run_cmd('free',on=True)['free'])
        self.assertFalse(self.c.arm)
        self.run_cmd('stop')
        self.assertFalse(self.c.free)
        self.assertFalse(self.c.quick)

    def test_direct_take_requires_free(self):
        hint=self.run_cmd('plan',text='切预监',direct=True)['hint']
        self.assertIn('只读预演',hint)
        self.assertFalse(self.writes)
        self.run_cmd('free',on=True)
        r=self.run_cmd('plan',text='切预监',direct=True)
        self.assertIn('直接切出',r['hint'])
        self.assertEqual(self.writes,[('take','')])
        self.assertEqual(self.rows[:2],('input3','input1'))

    def test_cut_to_named_source_stages_then_takes(self):
        self.run_cmd('free',on=True)
        r=self.run_cmd('plan',text='切二号机',direct=True)
        self.assertIn('先预监后切出',r['hint'])
        self.assertEqual(self.writes,[('preview','input2'),('take','')])
        self.assertEqual(self.rows[:2],('input2','input1'))
        # 已在主输出的目标被拦截
        self.assertRaises(ValueError,self.run_cmd,'plan',text='切二号机',direct=True)
        self.assertEqual(len(self.writes),2)

    def test_free_blocks_ambiguous(self):
        self.run_cmd('free',on=True)
        for s in ('切预监吗？','先别切一号机','切二号机然后切三号机'):
            self.assertRaises(ValueError,self.run_cmd,'plan',text=s,direct=True)
        self.assertFalse(self.writes)

    def layer_setup(self):
        self.c.quick=True
        self.layers={'a':'input1','b':'ddr1','c':'ddr2','d':'ddr4'}
        self.slot='8'
        self.tally={'v2':[True,False],'input1':[False,False]}
        self.c.dev.lights=lambda:self.tally
        self.rows=('v2','v1',True)
        self.mode={'v2':'true'}
        def xml(path):
            if 'shortcut_states' in path:
                vals=[('toggle_mix_effect_mode',self.mode.get('v2','true')),('set_mix_effect_bin_index',self.slot)]
                vals+= [(k+'_row_named_input',v) for k,v in self.layers.items()]
                names=b'<shortcut_state name="input1_long_name" value="cam1"/><shortcut_state name="input2_long_name" value="CAM2"/>'
                return b'<shortcut_states>'+names+b''.join(f'<shortcut_state name="v2_{k}" value="{v}"/>'.encode() for k,v in vals)+b'</shortcut_states>'
            return self.xml
        self.c.dev.request=xml
        def write(k,x,v):
            self.writes.append((k,x,v)); self.layers[x]=v
        self.c.dev.write_window=write
        self.c.poll();self.c.poll()

    def test_prepare_onair_me_allowed_only_in_free(self):
        self.layer_setup()
        self.assertRaises(ValueError,self.run_cmd,'plan',text='ME2的A通道换成DDR3',direct=True)
        self.assertFalse(self.writes)
        self.run_cmd('free',on=True)
        r=self.run_cmd('plan',text='ME2的A通道换成DDR3',direct=True)
        self.assertIn('已回读',r['hint'])
        self.assertEqual(self.writes,[('v2','a','ddr3')])

    def test_me_mode_voice_and_readback(self):
        self.assertEqual(server.parse_me_mode('ME1切换到Effect模式'),('v1','effect'))
        self.assertEqual(server.parse_me_mode('ME二切到效果模式。'),('v2','effect'))
        self.assertEqual(server.parse_me_mode('ME3 切回 Mix 模式'),('v3','mix'))
        self.assertIsNone(server.parse_me_mode('切预监'))
        self.mode={'v1':'false'}
        def xml(path):
            if 'shortcut_states' in path:
                return f'<shortcut_states><shortcut_state name="input1_long_name" value="cam1"/><shortcut_state name="v1_toggle_mix_effect_mode" value="{self.mode["v1"]}"/></shortcut_states>'.encode()
            return self.xml
        self.c.dev.request=xml
        calls=[]
        def set_mode(me,want):
            calls.append((me,want)); self.mode[me]='true' if want=='effect' else 'false'
        self.c.dev.set_me_mode=set_mode
        self.c.quick=True
        r=self.run_cmd('plan',text='ME1切换到Effect模式',direct=True)
        self.assertIn('Effect 模式 · 已回读',r['hint'])
        self.assertEqual(calls,[('v1','effect')])
        r=self.run_cmd('plan',text='ME1切回Mix模式',direct=True)
        self.assertIn('Mix 模式 · 已回读',r['hint'])
        self.assertEqual(calls[-1],('v1','mix'))
        # 在播 ME 未开直控时拒绝切模式
        self.c.rows=('v1','input1',True); self.c.lights={'v1':[True,False]}
        self.c.quick=True
        self.assertRaises(ValueError,self.run_cmd,'plan',text='ME1切换到Effect模式',direct=True)
        self.run_cmd('free',on=True)
        r=self.run_cmd('plan',text='ME1切换到Effect模式',direct=True)
        self.assertIn('Effect 模式',r['hint'])
