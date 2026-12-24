import unittest,studio
from types import SimpleNamespace
class Studio(unittest.TestCase):
 def test_forms(self):
  self.assertEqual(studio.parse('把ME3改成另一个双视窗')['inputs'],[4,6])
  self.assertEqual(studio.parse('ME二三视窗模板，左主持人中上海记者右深圳记者')['inputs'],[1,2,3])
  self.assertEqual(studio.parse('ME一双视窗模板，左边摄像机一右窗测试图十二')['inputs'],[1,12])
  self.assertFalse(studio.parse('ME3撤人名条')['titles'])
 def test_reject(self):
  for s in ['不要把ME3改成双视窗','ME2双视窗模板','ME1双窗左输入一右输入一','ME3双视窗然后切出']:
   self.assertRaises(ValueError,studio.parse,s)
 def test_route(self):
  for i in range(1,13):
   self.assertEqual(studio.signal('输入%d换成测试图'%i),(i,'TX%02d'%i))
  self.assertEqual(studio.signal('输入二换成测试图三'),(2,'TX03'))
  self.assertRaises(ValueError,studio.signal,'不要把输入一换成测试图')
