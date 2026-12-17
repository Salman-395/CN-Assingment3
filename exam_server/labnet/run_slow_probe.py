"""Run a small partial-frame probe and record server socket counts inside Docker lab."""
import json
import subprocess
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
OUT=HERE/"evidence"


def command(args,check=True):
    return subprocess.run(args,text=True,capture_output=True,check=check)


def established():
    result=command(["docker","exec","exam-lab-server","ss","-nt","state","established","sport","=",":9000"],check=False)
    return max(0,len(result.stdout.splitlines())-1)


def main():
    networks=json.loads(command(["docker","network","inspect","exam-lab-isolated"]).stdout)
    if not networks or not networks[0].get("Internal"): raise SystemExit("Refusing: network is not internal")
    before=established()
    probe=subprocess.Popen(["docker","exec","exam-lab-campus","python","/slow_client_probe.py","--clients","20","--hold-seconds","4"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    time.sleep(1)
    during=established()
    stdout,stderr=probe.communicate(timeout=10)
    after=established()
    if probe.returncode: raise SystemExit(stderr or stdout)
    data={"network":"exam-lab-isolated","probe":stdout.strip(),"established_server_sockets":{"before":before,"during":during,"after":after}}
    OUT.mkdir(exist_ok=True); path=OUT/"slow-client-smoke.json"
    path.write_text(json.dumps(data,indent=2),encoding="utf-8")
    print(path.read_text(encoding="utf-8"))


if __name__=="__main__":main()
