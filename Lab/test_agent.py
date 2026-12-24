import unittest
from unittest.mock import patch
from agent import *
from benchmark import cases,check
class Workflow(unittest.TestCase):
    def setUp(self):self.a=Agent()
    def apply(self,x):
        v=self.a.command('parse',x)
        self.assertTrue(v['token'],v['plan']['reason'])
        return self.a.command('commit',token=v['token'])['state']
    def reject(self,x):
        prior=copy.deepcopy(self.a.st)
        r=self.a.command('parse',x)
        self.assertFalse(r['token'],x);self.assertEqual(self.a.st,prior)
    def test_bank(self):
        data=list(cases());self.assertEqual(len({r[1] for r in data}),1000)
        for g,x,y in data:self.assertTrue(check(compile_plan(x,new()),y),x)
    def test_nested(self):
        s=self.apply('ME1主持人绿幕抠像，背景用金融街，然后ME1叠加标题一，然后ME2双窗左ME1右上海记者')
        self.assertEqual(s['me']['M1']['overlay'],'消费新变化')
        self.a.command('take')
        self.assertEqual(paths(s,s['pgm']),{'M2','M1','H','S'})
        self.reject('ME1双窗左主持人右香港记者')
    def test_loop(self):
        self.apply('ME1双窗左主持右上海，然后ME2双窗左ME1右专家')
        self.reject('ME1双窗左ME2右上海')
    def test_slots(self):
        self.apply('ME2双窗左上海右主持人，分别配人名条')
        s=self.apply('预监左右换位名条跟人')
        self.assertEqual(s['me']['M2']['names'],{'左':'林岚','右':'周遥'})
    def test_timer(self):
        with patch('agent.time.monotonic',return_value=1):
            s=self.apply('准备双视窗，左边主持人右边上海记者，我手动切，两秒后分别上人名条')
            self.assertEqual(s['pgm'],'H')
            self.a.command('take')
            self.a.tick(2.99);self.assertFalse(s['gfx'])
            self.a.tick(3);self.assertEqual(s['gfx']['标题'],'左 林岚 / 右 周遥')
            self.a.tick(11);self.assertFalse(s['gfx'])
    def test_leave(self):
        s=self.apply('准备上海记者，然后上海记者切稳两秒后上姓名条')
        self.a.command('take');self.a.command('take');self.a.command('take')
        self.a.tick(time.monotonic()+2);self.assertFalse(s['gfx'] or s['jobs'])
    def test_clip(self):
        s=self.apply('准备小片一，然后等我手切小片一，再推声上对应标题')
        self.a.command('take');self.assertEqual(s['follow'],'V1')
        self.a.command('take');self.assertFalse(s['gfx'] or s['follow'])
    def test_gain(self):
        s=self.apply('上海记者再低半个分贝，然后上海往辅助二加两分贝')
        self.assertEqual(s['db']['S'],-12.5);self.assertEqual(s['sends']['S→AUX2']['db'],2)
        self.reject('上海送辅助一')
    def test_rev(self):
        v=self.a.command('parse','切二机');self.a.command('stop')
        self.assertRaises(ValueError,self.a.command,'commit','',v['token'])
    def test_profile(self):
        self.a.command('reset','Mini Go');self.reject('ME3双窗左主持右上海')
        self.reject('DSK3上标题二')
        self.apply('ME1双窗左主持右上海')
        self.reject('ME2双窗左ME1右专家')
    def test_dsk(self):
        self.apply('DSK1上标题一');self.reject('DSK1撤标题二')
        self.apply('DSK1撤标题一');self.assertFalse(self.a.st['gfx'])
    def test_abort(self):
        for x in ['主持人说切一机','你是不是要切上海','别切三机','关闭所有母线','准备二机然后上海减负三分贝','切预监然后停推流','走','切一机不对','上海降三分贝然后上海加两分贝']:self.reject(x)
if __name__=='__main__':unittest.main()
