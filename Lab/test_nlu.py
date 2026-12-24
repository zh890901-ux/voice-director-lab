import unittest
from unittest.mock import patch
import server
import tc_names
import nlu
from Director.app import Control


def table():
    return {
        'input1':{'long_name':'主持人','short_name':'CAM1'},
        'input2':{'long_name':'上海记者','short_name':'CAM2'},
        'input4':{'long_name':'北京嘉宾','short_name':'4'},
        'input6':{'long_name':'香港连线','short_name':'CAM6'},
        'v1':{'long_name':'GLOBAL MARKETS','short_name':'ME1'},
    }


class NaturalLanguage(unittest.TestCase):
    def test_direct_prefix_and_me_alias(self):
        t=table()
        self.assertEqual(tc_names.resolve('直接切北京嘉宾',t,'INPUT6')[0],('take','input4'))
        self.assertEqual(tc_names.resolve('把北京嘉宾切出去',t,'INPUT6')[0],('take','input4'))
        self.assertEqual(tc_names.resolve('北京嘉宾准备',t,'INPUT6')[0],('preview','input4'))
        self.assertEqual(tc_names.resolve('M一准备',t,'INPUT6')[0],('preview','v1'))
        self.assertEqual(tc_names.resolve('艾美一准备',t,'INPUT6')[0],('preview','v1'))
        self.assertEqual(tc_names.resolve('ME1切出',t,'INPUT6')[0],('take','v1'))
        self.assertEqual(tc_names.resolve('把北京嘉宾放到预监',t,'INPUT6')[0],('preview','input4'))
        self.assertRaises(ValueError,tc_names.resolve,'切北京嘉宾吗',t,'INPUT6')

    def test_cmd_filter(self):
        self.assertEqual(nlu.clean_cmd(' 切北京嘉宾 '),'切北京嘉宾')
        self.assertEqual(nlu.clean_cmd('"ME1准备"'),'ME1准备')
        for bad in ('切北京嘉宾，然后切上海记者','切北京嘉宾吗','先别切北京嘉宾','切北京嘉宾；切上海记者',''):
            self.assertEqual(nlu.clean_cmd(bad),'')

    def test_fallback_gates(self):
        ctx={'catalog':{'signals':[{'id':'input4','labels':['北京嘉宾'],'words':['北京嘉宾']}]},'pgm':'input1','pvw':'input6'}
        with patch.object(nlu,'interpret',return_value='切北京嘉宾') as call:
            self.assertEqual(nlu.suggest_correction('把北京嘉宾丢到主画面',ctx,'k','cn',budget=2500,miss=True),'切北京嘉宾')
            self.assertEqual(call.call_count,1)
            # 命中缓存，不重复调用模型
            self.assertEqual(nlu.suggest_correction('把北京嘉宾丢到主画面',ctx,'k','cn',budget=2500,miss=True),'切北京嘉宾')
            self.assertEqual(call.call_count,1)
            for args in [('切北京嘉宾吗',True),('把北京嘉宾丢到主画面',False),('',True)]:
                self.assertEqual(nlu.suggest_correction(args[0],ctx,'k','cn',budget=2500,miss=args[1]),'')
            self.assertEqual(nlu.suggest_correction('把北京嘉宾丢到主画面',ctx,'','cn',budget=2500,miss=True),'')
            nlu.clear_cache()
        with patch.object(nlu,'interpret',return_value='切北京嘉宾吗？'):
            nlu.clear_cache()
            self.assertEqual(nlu.suggest_correction('把北京嘉宾丢到主画面',ctx,'k','cn',budget=2500,miss=True),'')


class DeviceFallback(unittest.TestCase):
    def setUp(self):
        nlu.clear_cache()
        c=Control()
        scope=patch.object(server,'tc',c);scope.start();self.addCleanup(scope.stop)
        sleep=patch('server.time.sleep',lambda s:None);sleep.start();self.addCleanup(sleep.stop)
        self.c=c
        self.rows=('input1','input6',True)
        self.writes=[]
        c.dev=type('Dev',(),{})()
        c.dev.host='192.168.1.7';c.dev.port=80
        c.dev.request=lambda path:b'<shortcut_states><shortcut_state name="input1_long_name" value="\xe4\xb8\xbb\xe6\x8c\x81\xe4\xba\xba"/><shortcut_state name="input4_long_name" value="\xe5\x8c\x97\xe4\xba\xac\xe5\x98\x89\xe5\xae\xbe"/><shortcut_state name="input6_long_name" value="\xe9\xa6\x99\xe6\xb8\xaf\xe8\xbf\x9e\xe7\xba\xbf"/></shortcut_states>'
        c.dev.state=lambda:self.rows
        c.dev.lights=lambda:{'input1':[True,False]}
        def write(action,value):
            self.writes.append((action,value))
            self.rows=(self.rows[0],value,True) if action=='preview' else (self.rows[1],self.rows[0],True)
        c.dev.write=write
        c.quick=True;c.poll(True);c.poll();c.free=True
        self.addCleanup(lambda:setattr(c,'free',False))

    def run_cmd(self,op,**kw):
        return server.tc_action(dict(op=op,epoch=self.c.epoch,rev=self.c.rev,**kw))

    def test_direct_cut_long_name(self):
        r=self.run_cmd('plan',text='直接切北京嘉宾',direct=True)
        self.assertIn('直接切出',r['hint'])
        self.assertEqual(self.writes,[('preview','input4'),('take','')])
        self.assertEqual(self.rows[:2],('input4','input1'))

    def test_llm_rewrite_rechecked_by_local_pipeline(self):
        with patch.object(server,'key','test-key'),patch.object(nlu,'suggest_correction',return_value='切北京嘉宾') as sug:
            r=self.run_cmd('plan',text='把北京嘉宾丢到主画面',direct=True,budget=2500)
        self.assertEqual(r['nlu']['cmd'],'切北京嘉宾')
        self.assertIn('智能理解为「切北京嘉宾」',r['hint'])
        self.assertEqual(self.writes,[('preview','input4'),('take','')])
        self.assertEqual(sug.call_args.kwargs['miss'],True)

    def test_llm_never_bypasses_negation(self):
        with patch.object(server,'key','test-key'),patch.object(nlu,'suggest_correction',return_value='切北京嘉宾') as sug:
            self.assertRaises(ValueError,self.run_cmd,'plan',text='先别切北京嘉宾',direct=True,budget=2500)
        sug.assert_not_called()
        self.assertFalse(self.writes)


if __name__=='__main__':unittest.main()
