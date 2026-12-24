"""Detached launcher for the isolated Qwen text API demo."""
import http.client, json, os, subprocess, sys, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
PORT = int(os.getenv("QWEN_DEMO_PORT", "18771"))
URL = f"http://127.0.0.1:{PORT}/"

def online():
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=1)
    try:
        conn.request("GET", "/ping")
        r = conn.getresponse()
        return r.status == 200 and json.loads(r.read(512)).get("app") == "qwen-api-demo"
    except Exception:
        return False
    finally:
        conn.close()

if not online():
    options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "cwd": str(BASE)}
    if os.name == "nt":
        options["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    env = dict(os.environ, QWEN_DEMO_NO_OPEN="1", PYTHONUTF8="1")
    subprocess.Popen([sys.executable, "-u", str(BASE / "qwen_api_demo.py")], env=env, **options)
    for _ in range(60):
        if online():
            break
        time.sleep(.2)
    else:
        raise SystemExit("Demo 启动失败；检查 Python 3 和端口 18771。")

print("Qwen API Demo 已运行：" + URL)
