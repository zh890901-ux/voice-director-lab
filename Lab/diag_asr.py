"""千问实时听写链路诊断（只在本机运行，不保存密钥、不写入服务状态）。

用法：
    cd Lab && ./.venv/bin/python diag_asr.py

脚本用 macOS 自带 say 生成一句测试口令（16 kHz 单声道 PCM），然后分别测试：
  [1] 主通道 qwen-audio-3.1-asr-flash-streaming：说完立即 finish-task
  [2] 主通道：说完补 1 秒静音再 finish-task（看句尾静音是否影响成句/结束）
  [3] 旧通道 qwen3-asr-flash-realtime：仅 commit 等终稿
  [4] 旧通道：commit 后立刻 session.finish
每项打印首帧、中间文字时间线、finish/commit 后多久出终稿、终稿文本。
"""
import base64, getpass, json, os, subprocess, sys, tempfile, time, uuid, wave
from pathlib import Path

import websocket
import qwen_api

STREAM_MODEL='qwen-audio-3.1-asr-flash-streaming'
def endpoint(region):
    host='dashscope-intl' if region=='intl' else 'dashscope'
    return 'wss://'+host+'.aliyuncs.com/api-ws/v1/inference'
def stream_task(action,ident):
    payload={'input':{}}
    if action=='run-task':
        payload.update(task_group='audio',task='asr',function='recognition',model=STREAM_MODEL,
                       parameters=dict(format='pcm',sample_rate=16000))
    return json.dumps(dict(header=dict(action=action,task_id=ident,streaming='duplex'),payload=payload),ensure_ascii=False)

REGION = 'cn'
TEXT = os.environ.get('DIAG_TEXT', 'ME2的A通道改成DDR1，B通道改成DDR2，然后一号机准备')
WAIT_FINISH = 25  # finish-task / commit 后最多等多久看结束事件


def make_pcm():
    with tempfile.TemporaryDirectory() as d:
        aiff, wav = Path(d) / 't.aiff', Path(d) / 't.wav'
        subprocess.run(['say', '-v', 'Tingting', TEXT, '-o', str(aiff)], check=True)
        subprocess.run(['afconvert', '-f', 'WAVE', '-d', 'LEI16@16000', '-c', '1', str(aiff), str(wav)], check=True)
        w = wave.open(str(wav))
        data = w.readframes(w.getnframes())
        print(f'测试语音「{TEXT}」：{w.getnframes()/16000:.2f} 秒，{len(data)} 字节 PCM16 16k 单声道')
        return data


def conn(url, timeout):
    return websocket.create_connection(url, header=['Authorization: Bearer ' + KEY],
        sslopt={'context': qwen_api.tls_context()}, timeout=timeout, redirect_limit=0)


def drain(ws, stop_at, until, printer):
    """读事件直到 until(evt) 为真或到点，容忍读超时。返回结束事件或 None。"""
    while time.monotonic() < stop_at:
        ws.settimeout(max(0.03, min(0.2, stop_at - time.monotonic())))
        try:
            raw = ws.recv()
        except websocket.WebSocketTimeoutException:
            continue
        except Exception as e:
            print(f'    recv 异常: {type(e).__name__} {str(e)[:120]}'); return None
        if not raw:
            print('    连接被服务端关闭'); return None
        try:
            evt = json.loads(raw) if isinstance(raw, str) else None
        except Exception:
            evt = None
        if not isinstance(evt, dict):
            print(f'    非 JSON 帧: {str(raw)[:80]!r}'); continue
        printer(evt)
        if until(evt):
            return evt
    return None


def test_primary(label, pcm, trailing_silence=0.0, timeout=8):
    print(f'\n[{label}] 主通道 qwen-audio-3.1-asr-flash-streaming'
          + (f' + 句尾静音 {trailing_silence}s' if trailing_silence else '') + ' · finish 后最多等 %ds' % WAIT_FINISH)
    ident = uuid.uuid4().hex
    t0 = time.monotonic()
    try:
        ws = conn(endpoint(REGION), timeout)
    except Exception as e:
        print(f'  连接异常 {time.monotonic()-t0:.2f}s: {type(e).__name__} {str(e)[:200]}'); return
    print(f'  TCP/TLS 完成 {time.monotonic()-t0:.2f}s')
    ws.settimeout(timeout)
    try:
        ws.send(stream_task('run-task', ident))
        first = json.loads(ws.recv())
    except Exception as e:
        print(f'  run-task 后首帧异常 {time.monotonic()-t0:.2f}s: {type(e).__name__} {str(e)[:200]}'); ws.close(timeout=.2); return
    head = first.get('header', {})
    print(f'  首帧 {time.monotonic()-t0:.2f}s: event={head.get("event")} error_code={head.get("error_code")} error_message={str(head.get("error_message"))[:160]}')
    if head.get('event') != 'task-started':
        print('  原始首帧:', json.dumps(first, ensure_ascii=False)[:400]); ws.close(timeout=.2); return

    stats = {'events': 0, 'result': 0, 'partials': 0, 'first_partial': None, 'last_text': ''}
    seen = set()
    def show(evt):
        h = evt.get('header', {})
        e = h.get('event')
        stats['events'] += 1
        if e == 'result-generated':
            stats['result'] += 1
            s = (evt.get('payload', {}).get('output') or {}).get('sentence') or {}
            text = s.get('text') or ''
            if s.get('heartbeat'):
                return
            key = (s.get('sentence_id'), s.get('sentence_end'), text)
            if key not in seen:
                seen.add(key)
                if stats['partials'] < 40:
                    t = time.monotonic() - t0
                    if stats['first_partial'] is None and text.strip():
                        stats['first_partial'] = t
                    if text.strip():
                        stats['partials'] += 1
                        print(f'  {t:6.2f}s 句{s.get("sentence_id")} {"终" if s.get("sentence_end") else "临时"} {text[:70]!r}')
            if text.strip():
                stats['last_text'] = text
        else:
            print(f'  {time.monotonic()-t0:6.2f}s event={e} error_code={h.get("error_code")} error_message={str(h.get("error_message"))[:160]} payload={json.dumps(evt.get("payload", {}), ensure_ascii=False)[:160]}')

    step = 2048
    for pos in range(0, len(pcm), step):
        ws.send_binary(pcm[pos:pos + step])
        drain(ws, time.monotonic() + 0.064, lambda e: False, show)
    if trailing_silence:
        zeros = b'\x00' * step
        for _ in range(int(trailing_silence * 16000 * 2 / step)):
            ws.send_binary(zeros)
            drain(ws, time.monotonic() + 0.064, lambda e: False, show)
    audio_ms = len(pcm) // 32 + int(trailing_silence * 1000)
    finish_sent = time.monotonic()
    ws.send(stream_task('finish-task', ident))
    evt = drain(ws, time.monotonic() + WAIT_FINISH,
                lambda e: e.get('header', {}).get('event') in ('task-finished', 'task-failed'), show)
    end = time.monotonic()
    name = evt.get('header', {}).get('event') if evt else '超时无结束事件'
    print(f'  —— 音频 {audio_ms} ms；result 事件 {stats["result"]} 个；首段文字 {stats["first_partial"] and round(stats["first_partial"],2)}s；'
          f'finish-task 后 {end-finish_sent:.2f}s 收到 {name}；最后句子文本={stats["last_text"][:80]!r}')
    ws.close(timeout=.2)


def test_legacy(label, pcm, with_finish, wait=WAIT_FINISH):
    print(f'\n[{label}] 旧通道 qwen3-asr-flash-realtime · ' + ('commit + session.finish' if with_finish else '仅 commit') + f' · 最多等 {wait}s')
    host = 'dashscope-intl' if REGION == 'intl' else 'dashscope'
    t0 = time.monotonic()
    try:
        ws = conn('wss://' + host + '.aliyuncs.com/api-ws/v1/realtime?model=qwen3-asr-flash-realtime', 8)
    except Exception as e:
        print(f'  连接失败 {time.monotonic()-t0:.2f}s: {type(e).__name__} {str(e)[:200]}'); return
    print(f'  已连接 {time.monotonic()-t0:.2f}s')

    def send(kind, **data):
        ws.send(json.dumps(dict(type=kind, event_id='evt_' + uuid.uuid4().hex[:16], **data)))

    st = {'texts': 0, 'first': None, 'events': 0, 'last': ''}
    def show(evt):
        st['events'] += 1
        t = evt.get('type', '?')
        now = time.monotonic() - t0
        if t.endswith('.text'):
            txt = (evt.get('text') or '') + (evt.get('stash') or '')
            if txt.strip():
                if st['first'] is None:
                    st['first'] = now
                if st['texts'] < 30:
                    st['texts'] += 1
                    st['last'] = txt
                    print(f'  {now:6.2f}s 临时 {txt[:70]!r}')
        elif t.endswith('.completed'):
            print(f'  {now:6.2f}s completed transcript={str(evt.get("transcript"))[:90]!r}')
        elif t == 'error' or t.endswith('.failed'):
            print(f'  {now:6.2f}s {t} {json.dumps(evt, ensure_ascii=False)[:220]}')
        elif t != 'session.updated':
            print(f'  {now:6.2f}s {t}')

    ws.settimeout(4)
    try: ws.recv()  # session.created
    except Exception as e: print(f'  未收到 session.created：{type(e).__name__} {str(e)[:100]}')
    send('session.update', session=dict(input_audio_format='pcm', sample_rate=16000,
        input_audio_transcription=dict(language='zh'), turn_detection=None))
    drain(ws, time.monotonic() + 1.0, lambda e: e.get('type') == 'session.updated', show)

    step = 2048
    for pos in range(0, len(pcm), step):
        send('input_audio_buffer.append', audio=base64.b64encode(pcm[pos:pos + step]).decode())
        drain(ws, time.monotonic() + 0.064, lambda e: False, show)
    commit_at = time.monotonic()
    send('input_audio_buffer.commit')
    if with_finish:
        send('session.finish')
    evt = drain(ws, time.monotonic() + wait,
                lambda e: e.get('type', '').endswith('.completed') or e.get('type') == 'session.finished'
                          or e.get('type', '').endswith('.failed') or e.get('type') == 'error', show)
    print(f'  —— commit 后 {time.monotonic()-commit_at:.2f}s 收到 {evt.get("type") if evt else "无 completed/finished（等待超时）"}；首段文字 {st["first"] and round(st["first"],2)}s；事件总数 {st["events"]}')
    ws.close(timeout=.2)


if __name__ == '__main__':
    if '--dry' in sys.argv:
        make_pcm(); print('dry ok（未联网）'); sys.exit(0)
    KEY = os.environ.get('DASHSCOPE_API_KEY') or getpass.getpass('百炼 API Key（不回显，仅本次诊断使用）: ').strip()
    if not KEY:
        print('未提供 Key'); sys.exit(1)
    print('Key 长度', len(KEY), '· 地域 cn · 密钥不会保存')
    pcm = make_pcm()
    for label, fn in (('[1]', lambda: test_primary('[1]', pcm)),
                      ('[2]', lambda: test_primary('[2]', pcm, trailing_silence=1.0)),
                      ('[3]', lambda: test_legacy('[3]', pcm, False)),
                      ('[4]', lambda: test_legacy('[4]', pcm, True))):
        try: fn()
        except Exception as e: print(f'  {label} 测试异常: {type(e).__name__} {str(e)[:200]}')
