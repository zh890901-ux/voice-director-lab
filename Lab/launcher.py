"""Start the loopback service independently of the launching terminal."""
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import webbrowser

BASE = Path(__file__).resolve().parent
PORT = int(os.environ.get("LAB_PORT", "18786"))
URL = f"http://127.0.0.1:{PORT}/"
LOG = BASE / "startup.log"


def running(starting=False):
    global PORT, URL
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=2)
    try:
        conn.request("GET", "/ping")
        response = conn.getresponse()
        info=json.loads(response.read(2048))
        if response.status != 200 or info.get("app") != "director-lab-2":
            raise RuntimeError(f"端口 {PORT} 已被其他服务使用。")
        if starting and info.get("network")=="stale":
            raise RuntimeError("新进程的本机代理不可用，请检查代理客户端后双击启动。")
        if info.get("tc2")!=(os.getenv("LAB_TC2")=="10.80.39.209") or info.get("voice")!="tc2-studio2" or info.get("network")=="stale":
            if starting:raise RuntimeError("启动端口已被其他版本占用，请再次启动。")
            if PORT>=18805:raise RuntimeError("请检查本机代理或重启导播服务")
            PORT+=1
            URL=f"http://127.0.0.1:{PORT}/"
            return running()
        return True
    except ConnectionRefusedError:
        return False
    except (OSError, http.client.HTTPException, ValueError, AttributeError) as exc:
        raise RuntimeError(f"端口 {PORT} 已占用，无法确认导播服务状态。") from exc
    finally:
        conn.close()


def start():
    if running():
        print("导播服务已经启动，继续使用当前台面。")
        return
    if sys.platform=='darwin' and os.getenv('LAB_TC2')=='10.80.39.209':
        print('TC2 联调期间请保持此终端打开，按 Control+C 停止。',flush=True)
        os.environ['LAB_PORT']=str(PORT)
        os.execv(sys.executable,[sys.executable,'-u',str(BASE/'server.py')])
    options = {}
    if os.name == "nt":
        options["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    with LOG.open("ab") as output:
        process = subprocess.Popen(
            [sys.executable, "-u", str(BASE / "server.py")],
            cwd=BASE, env=dict(os.environ, LAB_PORT=str(PORT), LAB_HEADLESS="1", PYTHONUTF8="1"),
            stdin=subprocess.DEVNULL, stdout=output, stderr=output,
            close_fds=True, **options)
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if running(starting=True):
            print("本机导播服务已启动，关闭启动窗口后可继续使用。")
            return
        if process.poll() is not None:
            raise RuntimeError(f"服务退出，退出码 {process.returncode}。请查看 {LOG}")
        time.sleep(.15)
    raise RuntimeError(f"服务未在 12 秒内响应，请查看 {LOG}")


def main():
    try:
        start()
    except (OSError, RuntimeError) as exc:
        print(f"启动失败 · {exc}", file=sys.stderr)
        return 1
    print(URL, flush=True)
    if not os.environ.get("LAB_HEADLESS"):
        if sys.platform == "darwin":
            opened = False
            for browser_app in ("Google Chrome", "Safari"):
                try:
                    subprocess.run(
                        ["/usr/bin/open", "-a", browser_app, URL],
                        check=True,
                        timeout=12,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    print(f"已在 {browser_app} 打开导播台。")
                    opened = True
                    break
                except (OSError, subprocess.SubprocessError):
                    continue
            if not opened:
                print("服务已运行，请在 Chrome 中打开上方地址。")
        else:
            try:
                if not webbrowser.open(URL):
                    print("请在浏览器中打开上方地址。")
            except (OSError, subprocess.SubprocessError, webbrowser.Error):
                print("服务已运行，请在浏览器中打开上方地址。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
