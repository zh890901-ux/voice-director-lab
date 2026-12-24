import unittest
from unittest.mock import patch
from agent import new,compile_plan,program_config
from live import window_hint

PHRASE='把主持人放在双视窗左边，然后上海的嘉宾放在双视窗的右边。'
class TestContext(unittest.TestCase):
    def test_positions(self):
        for x in (PHRASE,'上海嘉宾放到双窗右边，再把主持人放在左侧','双窗左边放主持人，然后右边放上海嘉宾','双视窗右上海的嘉宾左主持人'):
            r=compile_plan(x,new())
            self.assertTrue(r['ok'],(x,r['reason']))
            self.assertEqual(r['state']['me']['M1']['slots'],{'左':'H','右':'S'})
            self.assertEqual([a['op'] for a in r['steps']],['me.reserve','me.background','me.assign','me.assign','video.preview'])
    def test_template(self):
        s=compile_plan('ME2双窗左主持人右香港记者背景用夜景',new())['state']
        s['pvw']='B'
        r=compile_plan(PHRASE,s)
        self.assertEqual(r['state']['pvw'],'M2')
        self.assertEqual(r['state']['me']['M2']['bg'],'夜景')
        s['pgm']='M2'
        self.assertEqual(compile_plan(PHRASE,s)['state']['pvw'],'M1')
        self.assertFalse(compile_plan('ME2'+PHRASE,s)['ok'])
    def test_config(self):
        s=new()
        s['program']=program_config(dict(title='连线',aliases={'上海的嘉宾':'G'},me='M2',bg='红版'))
        r=compile_plan(PHRASE,s)
        self.assertEqual(r['state']['me']['M2']['slots']['右'],'G')
        self.assertEqual(r['state']['me']['M2']['bg'],'红版')
    def test_stop(self):
        for x in ('把主持人放在双窗左边，然后把上海嘉宾放在左边','如果'+PHRASE,PHRASE+'不要执行','双窗左主持人右主持人','双窗左主持人右北京嘉宾','把主持人放在双窗左边，然后切二机'):
            self.assertFalse(compile_plan(x,new())['ok'],x)
    def test_delay(self):
        r=compile_plan(PHRASE+'我切出后两秒上人名条',new())
        self.assertEqual([a.get('seconds') for a in r['steps'] if a['op']=='timer.delay'],[2])
        self.assertNotIn('video.take',[a['op'] for a in r['steps']])
    @patch('live.qwen_api.completion')
    def test_cloud(self,call):
        args=('双窗左手边安排主持人然后右手边安排上海嘉宾',new(),['']*4+['双窗','连线','H/S'],'demo','cn')
        call.return_value='H,S'
        self.assertEqual(window_hint(*args),'ME1双窗左主持人右上海记者')
        self.assertIn('连线',call.call_args.args[0]['messages'][1]['content'])
        for bad in ('S,H','H,E','切一机','0'):
            call.return_value=bad
            self.assertFalse(window_hint(*args))
