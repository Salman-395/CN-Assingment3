"""Five-run persistent versus per-request TIME_WAIT comparison in isolated lab."""
import json
import subprocess
from datetime import datetime,timezone
from pathlib import Path

HERE=Path(__file__).resolve().parent
OUT=HERE/"evidence"


def run(command):return subprocess.run(command,capture_output=True,text=True,check=True)

def timewait_count():
    text=run(["docker","exec","exam-lab-campus","ss","-ant","state","time-wait"]).stdout
    return max(0,len(text.splitlines())-1)


def main():
    network=json.loads(run(["docker","network","inspect","exam-lab-isolated"]).stdout)
    if not network or not network[0].get("Internal"):raise SystemExit("Refusing: network is not internal")
    results={"created_utc":datetime.now(timezone.utc).isoformat(),"network":"exam-lab-isolated","clients_per_run":50,"repetitions":5,"modes":{}}
    for mode in ("persistent","per-request"):
        rows=[]
        for rep in range(5):
            before=timewait_count()
            command=["docker","exec","exam-lab-campus","python","/app/loadgen.py","--host","exam-lab-server","--port","9000","--clients","50","--duration","0.1","--interval","30","--arrival","burst","--arrival-seconds","1","--mode",mode,"--seed",str(3000+rep)]
            run_data=json.loads(run(command).stdout)
            after=timewait_count()
            rows.append({"rep":rep+1,"connections":run_data["results"]["connections"],"errors":run_data["results"]["errors"],"client_time_wait_before":before,"client_time_wait_after":after,"client_time_wait_created":max(0,after-before),"save_latency":run_data["save_latency"]})
        results["modes"][mode]=rows
    OUT.mkdir(exist_ok=True); path=OUT/"timewait-5rep.json"
    path.write_text(json.dumps(results,indent=2),encoding="utf-8")
    print(json.dumps(results,indent=2))


if __name__=="__main__":main()
