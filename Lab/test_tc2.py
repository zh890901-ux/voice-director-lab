import unittest
from unittest.mock import patch
import server
from Director.app import Control

class TC2(unittest.TestCase):
    def setUp(self):
        c=Control()
        scope=patch.object(server,'tc',c)
        scope.start()
        self.addCleanup(scope.stop)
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
    def test_preview(self):
        self.assertIn('只读',self.run_cmd('plan',text='二号机准备。')['hint'])
        self.run_cmd('arm',scope='pvw',host='192.168.1.7')
        p=self.run_cmd('plan',text='二号机准备。')['plan']
        self.assertFalse(self.writes)
        r=self.run_cmd('confirm',id=p['id'])
        self.assertEqual((r['pgm'],r['pvw']),('input1','input2'))
        self.assertRaises(ValueError,self.run_cmd,'plan',text='切预监')
        self.assertRaises(ValueError,self.run_cmd,'confirm',id=p['id'])
        self.assertEqual(self.writes,[('preview','input2')])
    def test_change(self):
        self.run_cmd('arm',scope='both',host='192.168.1.7')
        p=self.run_cmd('plan',text='切预监')['plan']
        self.rows=('input1','input2',True)
        self.assertRaises(ValueError,self.run_cmd,'confirm',id=p['id'])
        self.assertFalse(self.writes)
        self.assertFalse(self.c.arm)
    def test_stop(self):
        self.run_cmd('arm',scope='pvw',host='192.168.1.7')
        p=self.run_cmd('plan',text='二号机准备')['plan']
        self.run_cmd('stop')
        self.assertRaises(ValueError,self.run_cmd,'confirm',id=p['id'])
        self.assertFalse(self.writes)
    def test_round(self):
        result=self.run_cmd('rehearse')
        self.assertEqual(len(result['report']),6)
        self.assertEqual(self.rows,('input1','input3',True))
        self.assertEqual(self.writes,[('preview','input2'),('take',''),('take',''),('preview','input3')])
        self.assertFalse(self.c.arm)
    def test_round_interrupt(self):
        original=self.c.dev.write
        def intercept(a,v):
            original(a,v)
            self.c.action({'op':'stop'})
        self.c.dev.write=intercept
        self.assertRaises(ValueError,self.run_cmd,'rehearse')
        self.assertEqual(len(self.writes),1)
        self.assertFalse(self.c.arm)
    def test_actual_console(self):
        self.rows=('v1','ddr1',True)
        self.c.poll();self.c.poll()
        for text in ('ME二准备','M/E 2 准备','合成二准备','艾美二准备'):
            self.assertIn('V2',self.run_cmd('plan',text=text)['hint'])
        self.assertIn('DDR1',self.run_cmd('plan',text='DDR一准备')['hint'])
        self.run_cmd('rehearse')
        self.assertEqual(self.writes,[('preview','v2'),('take',''),('take',''),('preview','ddr1')])
        self.assertEqual(self.rows,('v1','ddr1',True))
    def test_follow_cam(self):
        self.c.quick=True
        for t in ('一号机准备。','1号机准备','CAM 1准备','准备一机'):
            self.c.poll()
            self.run_cmd('plan',text=t,direct=True)
        self.assertEqual(self.writes,[('preview','input1')])
        self.xml=self.xml.replace(b'input1_long_name',b'ddr1_short_name')
        self.c.poll()
        self.run_cmd('plan',text='一号机准备',direct=True)
        self.assertEqual(self.rows,('input1','ddr1',True))
        self.assertFalse(self.c.pending)
    def test_no_wrong_source(self):
        self.c.quick=True
        for data in [self.xml.replace(b'CAM2',b'CAM1'),b'<none/>',self.xml.replace(b'cam1',b'cam3')]:
            self.xml=data
            self.assertRaises(ValueError,self.run_cmd,'plan',text='一号机准备',direct=True)
        self.assertFalse(self.writes)
    def test_only_preview(self):
        self.c.quick=True
        self.run_cmd('plan',text='切预监',direct=True)
        self.run_cmd('plan',text='一号机准备')
        for t in ('先别切一号机','一号机准备然后切预监','一号机准备吗？'):
            self.assertRaises(ValueError,self.run_cmd,'plan',text=t,direct=True)
        self.run_cmd('stop')
        self.run_cmd('plan',text='一号机准备',direct=True)
        self.assertFalse(self.writes)
    def window_setup(self,order='ab'):
        self.c.quick=True
        self.layers={'a':'ddr1','b':'ddr2','c':'ddr3','d':'ddr4'}
        self.slot='8'
        self.tally={'input1':[True,False],'v1':[False,False]}
        self.c.dev.lights=lambda:self.tally
        def xml(path):
            values={'toggle_mix_effect_mode':'true','set_mix_effect_bin_index':self.slot}
            values.update({k+'_row_named_input':v for k,v in self.layers.items()})
            return self.xml.replace(b'</shortcut_states>',(''.join(f'<shortcut_state name="v1_{k}" value="{v}"/>' for k,v in values.items())+'</shortcut_states>').encode())
        self.c.dev.request=xml
        def write(k,x,v):
            self.writes.append((k,x,v))
            self.layers[x]=v
        self.c.dev.write_window=write
        self.run_cmd('windows',me='v1',order=order)
    def test_double(self):
        self.window_setup()
        s='me1准备，左边一号机，右边ddr1。'
        self.assertTrue(server.compile_plan(s,server.Agent().st)['ok'])
        self.assertIn('只读',self.run_cmd('plan',text=s)['hint'])
        self.run_cmd('plan',text=s,direct=True)
        self.assertEqual(self.writes,[('v1','a','input1'),('v1','b','ddr1'),('preview','v1')])
        self.assertEqual(self.rows,('input1','v1',True))
    def test_spoken_me_one_delayed(self):
        self.window_setup()
        raw=self.c.dev.request
        count=[0]
        def delayed(path):
            count[0]+=1
            data=raw(path)
            if 2<=count[0]<=6:data=data.replace(b'v1_a_row_named_input" value="input1',b'v1_a_row_named_input" value="ddr1')
            return data
        self.c.dev.request=delayed
        self.run_cmd('plan',text='me一双视窗准备，左窗是camera一，右窗是播放器一。',direct=True)
        self.assertEqual(self.writes,[('v1','a','input1'),('v1','b','ddr1'),('preview','v1')])
    def test_reverse(self):
        self.window_setup('ba')
        self.run_cmd('plan',text='双视窗准备，右边 DDR 1，左边一号机。',direct=True)
        self.assertEqual(self.writes,[('v1','b','input1'),('preview','v1')])
    def test_block_live(self):
        self.window_setup()
        self.tally['v1'][0]=True
        with self.assertRaisesRegex(ValueError,'正在播出'):
            self.run_cmd('plan',text='ME1准备左一号机右DDR1',direct=True)
        self.tally['v1'][0]=False
        self.slot='9'
        with self.assertRaisesRegex(ValueError,'登记'):
            self.run_cmd('plan',text='ME1准备左一号机右DDR1',direct=True)
        self.assertFalse(self.writes)
    def test_invalid_double(self):
        self.window_setup()
        for s in ['ME1准备左一号机右DDR1然后切','ME1准备左一号机左DDR1','不要双窗左一号机右DDR1','双窗左一号机右INPUT1','双窗左一号机右DDR1吗','ME1准备左一号机']:
            self.assertRaises(ValueError,self.run_cmd,'plan',text=s,direct=True)
        self.assertFalse(self.writes)
    def test_readback(self):
        self.window_setup()
        self.c.dev.write_window=lambda *args:self.writes.append(args)
        self.assertRaises(ValueError,self.run_cmd,'plan',text='ME1准备左一号机右DDR1',direct=True)
        self.assertEqual(self.writes,[('v1','a','input1')])
        self.assertFalse(self.c.quick)
    def test_broken_pipe_recover(self):
        self.window_setup()
        self.c.dev.host='10.80.39.209'
        with patch.object(self.c.dev,'state',side_effect=[BrokenPipeError(32,'Broken pipe'),OSError(65,'No route to host')]):
            self.c.poll()
            self.assertFalse(self.c.quick)
            self.assertFalse(self.c.dev.windows)
            self.c.poll()
            self.assertIn('No route',self.c.err)
            self.assertEqual(self.c.read_failures,2)
        with patch.dict(server.os.environ,LAB_TC2=self.c.dev.host,LAB_TC2_PORT=str(self.c.dev.port)):
            self.c.poll()
            self.assertRaises(ValueError,self.run_cmd,'resumePreview',host=self.c.dev.host)
            self.c.poll()
            self.assertTrue(self.c.ready())
            self.assertFalse(self.c.quick)
            self.assertEqual(self.c.read_failures,0)
            self.assertTrue(self.run_cmd('resumePreview',host=self.c.dev.host)['quick'])
            self.assertFalse(self.c.arm)
            self.assertFalse(self.writes)
    def physical_setup(self):
        self.window_setup()
        self.c.dev.windows.clear()
        request=self.c.dev.request
        self.c.dev.request=lambda path:request(path).replace(b'v1_',b'v2_')
        self.tally['v2']=[False,True]
        self.layers.update(a='input1',b='ddr1')
    def test_ab_direct(self):
        self.physical_setup()
        original=self.rows
        s='发送指令-ME2的A通道改成DDR一，Me2的B通道改成摄像机1。'
        self.assertIn('只读',self.run_cmd('plan',text=s)['hint'])
        result=self.run_cmd('plan',text=s,direct=True)
        self.assertIn('B → INPUT1',result['hint'])
        self.assertEqual(self.writes,[('v2','a','ddr1'),('v2','b','input1')])
        self.run_cmd('plan',text='M/E 二，A层 DDR 1，B层 CAM1',direct=True)
        self.assertEqual(len(self.writes),2)
        self.assertEqual(self.rows,original)
    def test_cd(self):
        self.physical_setup()
        self.run_cmd('plan',text='ME二的C通道换成播放器二，然后D层接输入一',direct=True)
        self.assertEqual(self.writes,[('v2','c','ddr2'),('v2','d','input1')])
    def test_physical_block(self):
        self.physical_setup()
        for t in ('ME2 A改成DDR1，A改成DDR3','ME2 A改成DDR1，ME1 B接CAM1','ME2 A改成DDR1然后切预监','ME2 A用DDR1，B改成摄像机9','ME2 A改成DDR1？','不要ME2 A改成DDR1','ME2 A改成DDR1，B改成','ME2 A接DDR1然后'):
            self.assertRaises(ValueError,self.run_cmd,'plan',text=t,direct=True)
        self.tally['v2'][0]=True
        self.assertRaises(ValueError,self.run_cmd,'plan',text='ME2 A改成DDR1',direct=True)
        self.assertFalse(self.writes)
    def test_prepare_rows(self):
        self.physical_setup()
        self.layers.update(a='ddr1',b='input1')
        for s in ['准备ME2 的a通道换摄像机一，b通道换ddr1。','ME二准备，A层改一号机，B层换播放器一']:
            result=self.run_cmd('plan',text=s,direct=True)
            self.assertIn('A → INPUT1 · B → DDR1',result['hint'])
        self.assertEqual(self.writes,[('v2','a','input1'),('v2','b','ddr1')])
        for s in ['准备ME2的A通道换摄像机一，B通道换DDR1然后切预监','准备ME2的A通道换摄像机一，B通道换DDR1吗？']:
            self.assertRaises(ValueError,self.run_cmd,'plan',text=s,direct=True)
        self.assertEqual(len(self.writes),2)
