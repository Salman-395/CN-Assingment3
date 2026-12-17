"""Capture a small normal TCP exam exchange inside the internal Docker lab."""
import json
import subprocess
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
OUT=HERE/"evidence"


def run(args,check=True):return subprocess.run(args,text=True,capture_output=True,check=check)


def main():
    net=json.loads(run(["docker","network","inspect","exam-lab-isolated"]).stdout)
    if not net or not net[0].get("Internal"):raise SystemExit("Refusing: lab network is not internal")
    target="/data/exam-traffic.pcap"
    run(["docker","exec","exam-lab-server","sh","-c",f"rm -f {target}"])
    run(["docker","exec","-d","exam-lab-server","tcpdump","-i","eth0","-c","120","-w",target,"tcp","port","9000"])
    time.sleep(.5)
    run(["docker","exec","exam-lab-campus","python","/app/loadgen.py","--host","exam-lab-server","--port","9000","--clients","10","--duration","0.2","--interval","1","--arrival","burst","--seed","8108"])
    for _ in range(30):
        check=run(["docker","exec","exam-lab-server","test","-s",target],check=False)
        if check.returncode==0:break
        time.sleep(.2)
    OUT.mkdir(exist_ok=True); local=OUT/"e8-normal-exam-traffic.pcap"
    run(["docker","cp",f"exam-lab-server:{target}",str(local)])
    print(f"Captured normal internal TCP exam traffic to {local}")


if __name__=="__main__":main()
