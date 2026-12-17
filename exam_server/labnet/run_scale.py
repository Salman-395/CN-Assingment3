"""Run a bounded assignment-scale scenario across the internal lab's three client groups."""
import argparse
import concurrent.futures
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HERE=Path(__file__).resolve().parent
GROUPS=(("campus","exam-lab-campus",.5),("broadband","exam-lab-broadband",.3),("mobile","exam-lab-mobile",.2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--students",type=int,default=2000)
    p.add_argument("--model",choices=("async","threaded"),default="async")
    p.add_argument("--arrival",choices=("burst","uniform"),default="burst")
    p.add_argument("--arrival-seconds",type=float,default=60)
    p.add_argument("--duration",type=float,default=.2)
    p.add_argument("--submit-spread",type=float,default=5)
    p.add_argument("--timeout",type=float,default=30)
    p.add_argument("--hold-until",type=float,help="common seconds after run start for a synchronized submit spike")
    p.add_argument("--seed",type=int,default=812)
    a=p.parse_args()
    if not 1<=a.students<=2000:p.error("students must be between 1 and 2000")
    net=json.loads(subprocess.run(["docker","network","inspect","exam-lab-isolated"],capture_output=True,text=True,check=True).stdout)
    if not net or not net[0].get("Internal"):raise SystemExit("Refusing: lab Docker network is not internal")
    splits=[int(a.students*.5),int(a.students*.3)]
    splits.append(a.students-sum(splits))
    def run_group(group,container,count,seed):
        if count<=0:return group,{"results":{"logins":0,"errors":0}}
        cmd=["docker","exec",container,"python","/app/loadgen.py","--host","exam-lab-server","--port","9000","--clients",str(count),"--duration",str(a.duration),"--interval","30","--arrival",a.arrival,"--arrival-seconds",str(a.arrival_seconds),"--submit-spread",str(a.submit_spread),"--timeout",str(a.timeout),"--seed",str(seed)]
        if a.hold_until is not None:cmd.extend(["--hold-until",str(a.hold_until)])
        proc=subprocess.run(cmd,capture_output=True,text=True,check=True,timeout=600)
        return group,json.loads(proc.stdout)
    results={"created_utc":datetime.now(timezone.utc).isoformat(),"network":"exam-lab-isolated (internal)","config":vars(a),"groups":{}}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(run_group,name,container,count,a.seed+i) for i,((name,container,_),count) in enumerate(zip(GROUPS,splits))]
        for future in concurrent.futures.as_completed(futures):
            name,output=future.result(); results["groups"][name]=output
    results["totals"]={key:sum(group.get("results",{}).get(key,0) for group in results["groups"].values()) for key in ("logins","connections","saves","heartbeats","submits","errors","reconnects")}
    first=[g.get("submit_ack_first_epoch") for g in results["groups"].values() if g.get("submit_ack_first_epoch") is not None]
    last=[g.get("submit_ack_last_epoch") for g in results["groups"].values() if g.get("submit_ack_last_epoch") is not None]
    results["submit_ack_window_seconds"]=max(last)-min(first) if first and last else 0
    out=HERE/"evidence"; out.mkdir(exist_ok=True)
    results["server_model"]=a.model
    results["server_backlog"]=int(os.environ.get("SERVER_BACKLOG","256"))
    path=out/f"scale-{a.students}-{a.arrival}-{a.model}-backlog{results['server_backlog']}-seed{a.seed}.json"
    path.write_text(json.dumps(results,indent=2),encoding="utf-8")
    print(json.dumps({"saved_to":str(path),"totals":results["totals"],"submit_ack_window_seconds":results["submit_ack_window_seconds"],"group_latency":{"campus":results["groups"].get("campus",{}).get("save_latency"),"broadband":results["groups"].get("broadband",{}).get("save_latency"),"mobile":results["groups"].get("mobile",{}).get("save_latency")}},indent=2))


if __name__=="__main__":main()
