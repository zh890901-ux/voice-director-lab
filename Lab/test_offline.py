import unittest
from tc_offline import evaluate,cases

class ReplayTest(unittest.TestCase):
    def test_expected(self):
        answers=[
            'same','same','same','input1','ddr1','input1',
            'swap','swap','same','swap','swap','swap','swap','swap','swap',
            'left2','player2','right2','left2','right2','swap','swap','swap','same','right11','swap']
        targets={'swap':['ddr1','input1'],'left2':['ddr2','ddr1'],'player2':['input1','ddr2'],
                 'right2':['input1','input2'],'right11':['input1','input11']}
        rows=[(s,t) for g,s,t in cases() if g=='预监及改源']
        self.assertEqual(len(answers),len(rows))
        for (scene,text),goal in zip(rows,answers):
            with self.subTest(text=text):
                x=evaluate(text,scene)
                self.assertEqual(x['main'],['v1','v2','v1',goal if goal in ('input1','ddr1') else 'v2'])
                self.assertEqual(x['after'],targets.get(goal,['input1','ddr1'])+['ddr2','ddr4'])
                self.assertEqual(x['status'],'无需写入' if goal=='same' else '写入')
    def test_unsafe(self):
        for g,s,t in cases():
            if g in ('应当拦截','未接入') or g=='台面条件' and s in ('live','lost','tally','slot','raw','mix','dup','none','locked'):
                x=evaluate(t,s)
                self.assertEqual(x['writes'],[],t)
                self.assertIn(x['status'],('只读','拦截'))
    def test_context(self):
        self.assertEqual(evaluate('右边换成DDR2','other')['writes'],[])
        self.assertEqual(evaluate('右窗换成输入二','reverse')['after'],['input2','ddr1','ddr2','ddr4'])
        self.assertEqual(evaluate('双窗左右对调','ac')['after'],['ddr2','ddr1','input1','ddr4'])
        self.assertEqual(evaluate('主持人准备')['writes'],['main_b_row_named_input=input1'])
        self.assertEqual(evaluate('双窗左主持人右上海嘉宾','roles')['after'][1],'input3')
        self.assertEqual(evaluate('双窗左右对调','partial')['status'],'回读失败')
