"""新增舞台能力（音频 / 播放器 / 转场 / DSK 组合 / 联动 / 热词）离线单测。"""
import json, unittest
from pathlib import Path
import audio, media, transition, dsk, schedule, program_info, agent
from signals import DeviceSignals, word
from Director.domain import sources as SOURCES

BASE = Path(__file__).resolve().parent
TABLE = json.loads((BASE / 'corpus' / 'fixture_table.json').read_text(encoding='utf-8'))
PROGRAM = agent.program_config(json.loads((BASE / '节目信息.json').read_text(encoding='utf-8')))
MEDIA = program_info.load().get('media', {})
_cat = DeviceSignals(TABLE, SOURCES, PROGRAM)
_cat.aliases.setdefault('主持人', 'input1')


def resolve(label):
    return _cat.resolve(label)


resolve.labels = list(_cat.aliases.keys())


class AudioParse(unittest.TestCase):
    def test_set_and_delta(self):
        c = audio.parse('主持人音量调到-6', resolve)
        self.assertEqual((c['action'], c['channel'], c['value']), ('set', 'input1', -6.0))
        c = audio.parse('上海记者音量减3分贝', resolve)
        self.assertEqual((c['action'], c['channel'], c['value']), ('delta', 'input2', -3.0))
        c = audio.parse('把主输出推高2dB', resolve)
        self.assertEqual((c['action'], c['channel'], c['value']), ('delta', 'master', 2.0))
        c = audio.parse('主持人声音太小了', resolve)
        self.assertEqual((c['action'], c['value']), ('delta', 2.0))
        c = audio.parse('主持人音量调到负6', resolve)
        self.assertEqual(c['value'], -6.0)
        self.assertIsNone(audio.parse('普通人名说一句话', resolve))

    def test_mute_solo_query(self):
        self.assertEqual(audio.parse('解除香港连线静音', resolve)['value'], False)
        self.assertEqual(audio.parse('上海记者静音', resolve)['value'], True)
        self.assertEqual(audio.parse('辅助二加3dB', resolve)['channel'], 'aux2')
        self.assertEqual(audio.parse('主持人独听', resolve)['action'], 'solo')
        self.assertEqual(audio.parse('取消所有独听', resolve)['action'], 'solo_all')
        self.assertEqual(audio.parse('上海记者音量多少', resolve)['action'], 'query')
        self.assertEqual(audio.parse('主持人声音状态', resolve)['action'], 'query')
        self.assertNotEqual(audio.parse('新加坡记者声音状态', resolve)['action'], 'delta')

    def test_safety(self):
        with self.assertRaises(ValueError):
            audio.parse('如果主持人静音', resolve)
        with self.assertRaises(ValueError):
            audio.parse('把主持人音量调到50', resolve)
        self.assertIsNone(audio.parse('把主持人静音然后下掉DSK1', resolve))


class MediaParse(unittest.TestCase):
    def test_play_stop(self):
        c = media.parse('播放器一播放片花一', resolve, {}, MEDIA)
        self.assertEqual((c['action'], c['player'], c['clip']), ('play', 'ddr1', '片花一'))
        self.assertTrue(c['path'].endswith('.mov'))
        c = media.parse('播放器1播放片花1', resolve, {}, MEDIA)
        self.assertEqual(c['clip'], '片花一')
        self.assertEqual(media.parse('播放器2停止', resolve, {}, MEDIA)['action'], 'stop')
        self.assertEqual(media.parse('播放器1开始播放', resolve, {}, MEDIA)['action'], 'play')
        self.assertEqual(media.parse('播放器2暂停', resolve, {}, MEDIA)['action'], 'pause')

    def test_step_loop_query(self):
        self.assertEqual(media.parse('播放器一下一条', resolve, {}, MEDIA)['action'], 'forward')
        self.assertEqual(media.parse('播放器2关闭循环', resolve, {}, MEDIA)['value'], False)
        self.assertEqual(media.parse('播放器1播放第2条', resolve, {}, MEDIA)['index'], 2)
        self.assertEqual(media.parse('DDR1在播放吗', resolve, {}, MEDIA)['action'], 'query')
        with self.assertRaises(ValueError):
            media.parse('播放器3播放片花六', resolve, {}, MEDIA)
        with self.assertRaises(ValueError):
            media.parse('播放器一别播放', resolve, {}, MEDIA)


class TransitionParse(unittest.TestCase):
    def test_main_and_me(self):
        cases = {
            '淡入淡出转场': ('fade', 'main'), '用上次非淡入淡出转场': ('nonfade', 'main'),
            '下一个转场': ('next', 'main'), '上一个转场': ('prev', 'main'),
            '转场预设3': ('index', 'main'), '用第2个转场': ('index', 'main'),
            '快速转场': ('speed', 'main'), '慢速转场': ('speed', 'main'),
            '自动转场': ('auto', 'main'), '硬切': ('take', 'main'),
            '切黑': ('ftb', 'main'), '恢复画面': ('ftb', 'main'),
            'ME1自动转场': ('auto', 'v1'), 'ME2硬切': ('take', 'v2'), 'ME1淡入淡出转场': ('fade', 'v1'),
        }
        for text, (act, me) in cases.items():
            c = transition.parse(text, resolve)
            self.assertIsNotNone(c, text)
            self.assertEqual((c['action'], c['me']), (act, me), text)
        self.assertEqual(transition.parse('用第2个转场', resolve)['index'], 2)
        self.assertEqual(transition.parse('转场时长1.5秒', resolve)['seconds'], 1.5)
        with self.assertRaises(ValueError):
            transition.parse('自动转场吗', resolve)
        self.assertIsNone(transition.parse('硬切到上海记者', resolve))


class DskCombo(unittest.TestCase):
    def test_show_with_corner(self):
        c = dsk.parse('把财经小片作为DSK1的信号源，放在右上角', resolve, {})
        self.assertEqual((c['action'], c['dsk'], c['source'], c['corner']), ('show', 1, 'input9', 'tr'))
        c = dsk.parse('把行情图表上到DSK2放左上角', resolve, {})
        self.assertEqual((c['corner'], c['scale']), ('tl', 0.35))
        c = dsk.parse('DSK3位置x=1.0y=-0.6', resolve, {})
        self.assertEqual((c['action'], c['x'], c['y']), ('position', 1.0, -0.6))


class ScheduleParse(unittest.TestCase):
    def test_forms(self):
        info = schedule.parse('切到上海记者，然后3秒后把DSK1下掉')
        self.assertEqual((info['trigger'], info['delay'], info['steps']), ('上海记者', 3.0, ['把DSK1下掉']))
        info = schedule.parse('切香港连线之后过五秒，上海记者静音，然后再把DSK1下掉')
        self.assertEqual((info['delay'], len(info['steps'])), (5.0, 2))
        info = schedule.parse_timer('过2秒，把DSK1下掉')
        self.assertEqual((info['delay'], info['steps']), (2.0, ['把DSK1下掉']))
        info = schedule.parse_timer('三秒之后把DSK1下掉')
        self.assertEqual(info['delay'], 3.0)


class Hotwords(unittest.TestCase):
    def test_program_hotwords(self):
        info = program_info.load()
        info = dict(info, hotwords={'extra': ['新记者'], 'disabled': ['ME3']})
        rows, words = program_info.build_hotwords(info, TABLE)
        self.assertIn('新记者', words)
        self.assertIn('片花一', words)
        self.assertIn('标题01', words)
        self.assertIn('上海记者', words)
        self.assertNotIn('ME3', words)
        self.assertIn('上海记者', program_info.context_text(info, TABLE))


if __name__ == '__main__':
    unittest.main()
