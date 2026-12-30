"""语音导播本地服务的小客户端（供 drill / 自检脚本使用）。

从 / 页面取出会话令牌，按页面同样的方式调用 /tc（需要 X-Lab 与同源 Origin）。
"""
import http.client, json, re

HOST = '127.0.0.1'


class LabClient:
    def __init__(self, port=18778):
        self.port = port
        self.token = None
        self._refresh_token()

    def _raw(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection(HOST, self.port, timeout=30)
        try:
            c.request(method, path, body=body, headers=headers or {})
            r = c.getresponse()
            data = r.read()
            return r.status, data
        finally:
            c.close()

    def _refresh_token(self):
        st, data = self._raw('GET', '/')
        if st != 200:
            raise RuntimeError('无法打开语音导播页面 HTTP %s' % st)
        m = re.search(rb'<meta name="lab-session" content="([^"]+)"', data)
        if not m:
            m = re.search(rb"const TOKEN='([^']+)'", data)
        if not m:
            raise RuntimeError('未能从首页取得会话令牌')
        self.token = m.group(1).decode()

    def post(self, path, payload):
        if self.token is None:
            self._refresh_token()
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        hdr = {'Content-Type': 'application/json', 'Origin': f'http://{HOST}:{self.port}',
               'X-Lab': self.token, 'Content-Length': str(len(body))}
        st, data = self._raw('POST', path, body, hdr)
        try:
            out = json.loads(data.decode('utf-8'))
        except Exception:
            raise RuntimeError('非 JSON 响应 HTTP %s: %r' % (st, data[:120]))
        if st != 200 or (isinstance(out, dict) and out.get('error')):
            raise RuntimeError((out or {}).get('error') or ('HTTP %s' % st))
        return out

    def view(self):
        return self.post('/tc', {'op': 'view'})

    def tc(self, payload):
        return self.post('/tc', payload)

    def free(self, on=True):
        return self.post('/tc', {'op': 'free', 'on': bool(on)})

    def plan(self, text, direct=True, budget=1800):
        v = self.view()
        return self.post('/tc', {'op': 'plan', 'text': text, 'direct': direct,
                                 'epoch': v['epoch'], 'rev': v['rev'], 'budget': budget})

    def cmd(self, text, direct=True):
        """执行一条口令并返回 (ok, hint)；失败返回 (False, 错误文本)。"""
        try:
            out = self.plan(text, direct=direct)
            return True, (out.get('hint') or '已执行')
        except RuntimeError as e:
            return False, str(e)
