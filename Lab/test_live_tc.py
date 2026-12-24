import json, queue, types, sys, unittest
from unittest.mock import patch
import live

class Realtime(unittest.TestCase):
    def stream(self, last):
        events = queue.Queue()
        sent = []
        def send(raw):
            msg = json.loads(raw)
            sent.append(msg)
            if msg["type"] == "session.finish":
                events.put(dict(type="conversation.item.input_audio_transcription.text", text="二号机"))
                events.put(last)
        sock = types.SimpleNamespace(send=send, recv=lambda:json.dumps(events.get(timeout=1)),
                                     settimeout=lambda t:None, close=lambda timeout:None)
        with patch.dict(sys.modules, websocket=types.SimpleNamespace(create_connection=lambda *a,**k:sock)), patch("live.qwen_api.tls_context"):
            stream = live.Live("test","cn")
            stream.q.put(bytes(2048))
            stream.q.put(None)
            self.assertTrue(stream.end.wait(2))
        self.assertEqual(stream.model,"qwen3-asr-flash-realtime")
        self.assertEqual([m["type"] for m in sent],["session.update","input_audio_buffer.append","input_audio_buffer.commit","session.finish"])
        self.assertEqual(sent[0]["session"],dict(input_audio_format="pcm",sample_rate=16000,input_audio_transcription=dict(language="zh"),turn_detection=None))
        return stream

    def test_complete(self):
        s = self.stream(dict(type="conversation.item.input_audio_transcription.completed", transcript="一号机准备"))
        self.assertEqual((s.error,s.final,s.partial),("","一号机准备",""))

    def test_unfinished(self):
        for last in [dict(type="session.finished"),dict(type="conversation.item.input_audio_transcription.completed",transcript="")]:
            s = self.stream(last)
            self.assertTrue(s.error)
            self.assertFalse(s.final)
