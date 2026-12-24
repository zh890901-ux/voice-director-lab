import unittest
import tc_template

class TemplateGeometry(unittest.TestCase):
    def test_box_units(self):
        g=tc_template.box_to_tc([78,224,870,569])
        self.assertAlmostEqual(g['scale_x'],0.4531,places=3)
        self.assertAlmostEqual(g['scale_y'],0.5269,places=3)
        self.assertAlmostEqual(g['position_x'],-0.828,places=2)
        self.assertAlmostEqual(g['position_y'],-0.058,places=2)

    def test_plans_follow_registry(self):
        me1=tc_template.plan('ME1')
        names={k:v for k,v in me1}
        self.assertEqual(names['v1_select_effect_mode'],'true')
        self.assertEqual(names['v1_a_row_named_input'],'input1')
        self.assertEqual(names['v1_b_row_named_input'],'input2')
        self.assertEqual(names['v1_a_scale_x'],'0.4531')
        me2=tc_template.plan('ME2')
        names2={k:v for k,v in me2}
        self.assertEqual(names2['v2_c_row_named_input'],'input3')
        self.assertIn('v2_c_scale_y',names2)
        me3=tc_template.plan('ME3')
        names3={k:v for k,v in me3}
        self.assertEqual(names3['v3_a_row_named_input'],'input4')
        self.assertEqual(names3['v3_b_row_named_input'],'input6')
        self.assertTrue(all(n.startswith('v1_') for n,_ in me1))

if __name__=='__main__':unittest.main()
