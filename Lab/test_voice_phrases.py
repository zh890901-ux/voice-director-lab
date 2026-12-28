import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import tc_windows, signals, nlu, agent
from Director.domain import sources

TABLE={f'input{i}':{'long_name':n,'short_name':str(i)} for i,n in enumerate(
    ['camera一','上海记者','深圳记者','北京嘉宾','全景','香港连线','新加坡记者','行情图表','财经小片','远程专家','数据大屏','备用线路'],1)}

class WindowPhrases(unittest.TestCase):
    def test_real_sentence_with_interjection_and_fillers(self):
        text='好，准备双视窗，左边是 camera 一，右边是呃新加坡的专家。'
        parsed=tc_windows.parse_windows(text)
        self.assertEqual(parsed,(None,{'左':'camera1','右':'呃新加坡的专家'}))
        reg=signals.DeviceSignals(TABLE,sources,None)
        self.assertEqual(reg.resolve(parsed[1]['左'],window=True),'input1')
        self.assertEqual(reg.resolve(parsed[1]['右'],window=True),'input7')

    def test_fuzzy_one_char_signal(self):
        reg=signals.DeviceSignals(TABLE,sources,None)
        self.assertEqual(reg.resolve('财经小编'),'input9')
        self.assertEqual(reg.resolve('财经小片'),'input9')
        with self.assertRaises(ValueError):reg.resolve('财经大字')

    def test_role_suffix_synonyms(self):
        reg=signals.DeviceSignals(TABLE,sources,None)
        for w in ('新加坡的专家','新加坡专家','新加坡的记者','上海的专家','北京的嘉宾'):
            self.assertTrue(reg.resolve(w).startswith('input'))
        self.assertEqual(reg.resolve('上海的专家'),'input2')
        self.assertEqual(reg.resolve('北京的专家'),'input4')

    def test_three_window_maps_to_three_layer_template_not_me3(self):
        self.assertEqual(tc_windows.parse_layout('三视窗准备。'),'v2')
        self.assertEqual(tc_windows.parse_layout('准备三视窗'),'v2')
        self.assertEqual(tc_windows.parse_layout('ME2三视窗准备'),'v2')
        self.assertEqual(tc_windows.parse_layout('ME3三视窗准备'),'v3')
        self.assertIsNone(tc_windows.parse_layout('双视窗准备'))

    def test_clean_keeps_three_window_meaning(self):
        self.assertEqual(agent.clean('三视窗准备。'),'3窗准备')


class NluGuard(unittest.TestCase):
    CTX={'templates':{'ME1':{'层':2},'ME2':{'层':3},'ME3':{'层':2}}}
    def test_rejects_me3_for_three_window(self):
        self.assertFalse(nlu._consistent('三视窗准备','ME3准备',self.CTX))
        self.assertFalse(nlu._consistent('三视窗准备','ME4准备',self.CTX))
        self.assertTrue(nlu._consistent('三视窗准备','ME2准备',self.CTX))
        self.assertFalse(nlu._consistent('ME1准备','ME2准备',self.CTX))
        self.assertTrue(nlu._consistent('准备双视窗','双窗准备',self.CTX))
        self.assertFalse(nlu._consistent('三视窗准备','双窗准备',self.CTX))

    def test_asr_garble_can_be_rewritten_only_when_consistent(self):
        self.assertTrue(nlu._consistent('好，背双十创。','双窗准备',self.CTX))

if __name__=='__main__':unittest.main()
