"""Isolated text-model API smoke demo. No hardware or Director imports."""
import json, os, secrets, ssl, threading, time, urllib.error, urllib.parse, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
PORT = int(os.getenv("QWEN_DEMO_PORT", "18771"))
TOKEN = secrets.token_urlsafe(24)
MODELS = {"qwen4-max", "qwen3.7-plus", "qwen3.8-flash"}

if __package__:
    from .qwen_api import tls_context
else:
    from qwen_api import tls_context

def api_call(key, region, model, prompt):
    host = "dashscope-intl.aliyuncs.com" if region == "intl" else "dashscope.aliyuncs.com"
    system = (
        "你是直播导播口令解析测试器。只分析自然语言，不调用设备。"
        "将每条口令转成 JSON：commands 数组，每项含 original、actions（有序步骤）、"
        "conditions（手动切换、延时、片尾等触发条件）、uncertainties（歧义或缺失信息）、"
        "blocked（冲突或不能安全执行的部分）。准备/预监不是切出；明确否定必须保留；"
        "不要补猜信号、声道、包装或动作。只输出 JSON。"
    )
    body = {
        "model": model,
        "temperature": 0,
        **({"enable_thinking": False} if model == "qwen3.8-flash" else {}),
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        "https://" + host + "/compatible-mode/v1/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=35, context=tls_context()) as response:
            http_status = response.status
            payload = json.load(response)
        choices = payload.get("choices") or []
        if not choices or not isinstance(choices[0], dict):
            raise ValueError("响应中没有 choices；返回字段：" + ", ".join(payload.keys()))
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, list):
            content = "".join(
                x.get("text", "") for x in content
                if isinstance(x, dict) and isinstance(x.get("text"), str)
            )
        if not isinstance(content, str) or not content.strip():
            reason = choices[0].get("finish_reason")
            raise ValueError("模型未返回文本内容" + ("（结束原因：" + str(reason) + "）" if reason else ""))
        return {
            "ok": True,
            "http": http_status,
            "model": payload.get("model", model),
            "ms": round((time.monotonic() - started) * 1000),
            "usage": payload.get("usage"),
            "content": content[:16000],
        }
    except urllib.error.HTTPError as exc:
        try:
            error_body = json.loads(exc.read(4096))
            error_obj = error_body.get("error", error_body)
            detail = error_obj.get("message", "") if isinstance(error_obj, dict) else str(error_obj)
            api_code = error_obj.get("code") if isinstance(error_obj, dict) else None
        except Exception:
            detail = ""
            api_code = None
        detail = str(detail).replace(key, "[已隐藏]")[:500]
        hint = {
            400: "请求参数、模型 ID 或模型权限不匹配",
            401: "Key 无效，或 Key 与地域/计费方案不匹配",
            403: "账号或模型权限受限",
            404: "模型或 API 地址不存在",
            429: "额度不足或触发频率限制",
        }.get(exc.code, "百炼返回 HTTP 错误")
        return {"ok": False, "http": exc.code, "code": api_code, "model": model, "ms": round((time.monotonic() - started) * 1000), "error": hint + (" · " + detail if detail else "")}
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, ssl.SSLCertVerificationError):
            message = "HTTPS 证书校验失败；未关闭证书校验。请检查本机代理证书信任。"
        elif isinstance(reason, ConnectionRefusedError):
            proxies = urllib.request.getproxies()
            proxy = proxies.get("https") or proxies.get("all") or proxies.get("http")
            if proxy:
                parsed = urllib.parse.urlsplit(proxy)
                addr = (parsed.hostname or "代理") + ((":" + str(parsed.port)) if parsed.port else "")
                message = "代理 " + addr + " 拒绝连接；确认代理运行，并在代理端口变化后重新启动此 Demo。"
            else:
                message = "连接被拒绝；检查网络是否允许访问百炼 443 端口。"
        elif isinstance(reason, TimeoutError):
            message = "连接百炼超时；检查代理、DNS 与网络出口。"
        else:
            message = "网络连接失败：" + str(reason)[:240]
        return {"ok": False, "model": model, "ms": round((time.monotonic() - started) * 1000), "error": message}
    except Exception as exc:
        message = str(exc).replace(key, "[已隐藏]")[:400]
        return {"ok": False, "model": model, "ms": round((time.monotonic() - started) * 1000), "error": "响应解析失败：" + message}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj, status=200, html=False):
        raw = obj.encode("utf-8") if html else json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8" if html else "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def valid_origin(self):
        return self.headers.get("Host") == "127.0.0.1:" + str(self.server.server_port)

    def do_GET(self):
        if not self.valid_origin():
            return self.reply({}, 403)
        if self.path == "/ping":
            return self.reply({"app": "qwen-api-demo"})
        if self.path != "/":
            return self.reply({}, 404)
        page = (BASE / "qwen_api_demo.html").read_text("utf-8").replace("DEMO_TOKEN", TOKEN)
        self.reply(page, html=True)

    def do_POST(self):
        if (not self.valid_origin() or self.headers.get("Origin") != "http://" + self.headers["Host"]
                or self.headers.get("X-Demo") != TOKEN):
            return self.reply({"error": "页面会话已失效，请刷新"}, 403)
        if self.path != "/test":
            return self.reply({}, 404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 100000:
                raise ValueError("测试文本长度不正确")
            data = json.loads(self.rfile.read(size))
            key = data.get("key", "").strip()
            region = data.get("region")
            model = data.get("model")
            prompt = data.get("prompt", "").strip()
            if not key or len(key) > 2048 or not key.isascii() or not key.isprintable() or " " in key:
                raise ValueError("密钥包含非英文字符或空格，请只粘贴完整 API Key")
            if region not in ("cn", "intl"):
                raise ValueError("请选择北京或新加坡地域")
            if model not in MODELS:
                raise ValueError("请选择支持的测试模型")
            if not 10 <= len(prompt) <= 6000:
                raise ValueError("测试指令长度须为 10 至 6000 字符")
            return self.reply(api_call(key, region, model, prompt))
        except ValueError as exc:
            return self.reply({"error": str(exc)}, 400)
        except Exception:
            return self.reply({"error": "测试请求格式错误"}, 400)

def run():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = "http://127.0.0.1:" + str(server.server_port) + "/"
    print("Qwen API Demo | " + url, flush=True)
    if not os.getenv("QWEN_DEMO_NO_OPEN"):
        webbrowser.open(url)
    server.serve_forever()

if __name__ == "__main__":
    run()
