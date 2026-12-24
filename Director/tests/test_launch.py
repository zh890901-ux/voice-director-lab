"""Portable smoke test for the actual platform launcher, with no external calls."""
import os,sys,unittest,subprocess,urllib.request
from pathlib import Path

class Boot(unittest.TestCase):
    def test_launcher(self):
        root=Path(__file__).resolve().parents[1]
        windows=sys.platform=='win32'
        command=['cmd.exe','/d','/c','Start-Windows.cmd'] if windows else ['/bin/bash','Start-Mac.command']
        env=dict(os.environ,TC_NO_OPEN='1',TC_PORT='0',PYTHONUNBUFFERED='1')
        env.pop('DASHSCOPE_API_KEY',None)
        proc=subprocess.Popen(command,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        try:
            line=proc.stdout.readline().decode(errors='replace').strip()
            self.assertTrue(line.startswith('Director | http://127.0.0.1:'),line)
            with urllib.request.urlopen(line.split(' | ')[1],timeout=3) as r:
                self.assertIn('声控导播',r.read().decode())
        finally:
            if windows:subprocess.run(['taskkill','/T','/F','/PID',str(proc.pid)],capture_output=True)
            else:proc.terminate()
            proc.wait(timeout=5)
            proc.stdout.close()
