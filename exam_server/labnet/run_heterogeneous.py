"""Small reproducible client-path comparison using the isolated containers."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HERE=Path(__file__).resolve().parent
OUT=HERE/"evidence"
GROUPS=(("campus","exam-lab-campus",101),("broadband","exam-lab-broadband",202),("mobile","exam-lab-mobile",303))


def main():
    OUT.mkdir(exist_ok=True)
    results={"created_utc":datetime.now(timezone.utc).isoformat(),"network":"exam-lab-isolated (Docker internal)","students_per_path":10,"repetitions":5,"paths":{}}
    for group,container,seed in GROUPS:
        rows=[]
        for rep in range(5):
            command=["docker","exec",container,"python","/app/loadgen.py","--host","exam-lab-server","--port","9000","--clients","10","--duration","0.5","--interval","0.2","--arrival","uniform","--arrival-seconds","0.2","--seed",str(seed+rep)]
            completed=subprocess.run(command,capture_output=True,text=True,check=True)
            rows.append(json.loads(completed.stdout))
        results["paths"][group]=rows
    group_saves=[sum(run["results"]["saves"] for run in runs)/50 for runs in results["paths"].values()]
    results["group_level_jain_saves_per_student"]=(sum(group_saves)**2)/(len(group_saves)*sum(x*x for x in group_saves))
    path=OUT/"heterogeneous-5rep.json"
    path.write_text(json.dumps(results,indent=2),encoding="utf-8")
    print(f"Saved per-path measurements to {path}")


if __name__=="__main__":main()
