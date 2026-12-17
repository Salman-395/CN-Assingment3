"""Run the local E1/E2/E3/E5 scenario matrix for both server models."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent

SCENARIOS={
    "E1-ramp":{"levels":[100,500,1000,2000],"arrival":"uniform","arrival_seconds":60,"duration":5,"interval":1},
    "E2-burst":{"clients":200,"arrival":"burst","arrival_seconds":1,"duration":2,"interval":1},
    "E3-deadline":{"clients":200,"arrival":"uniform","arrival_seconds":5,"duration":1,"interval":1,"submit_spread":5},
    "E4-reuse":{"clients":100,"arrival":"uniform","arrival_seconds":10,"duration":3,"interval":1,"modes":["persistent","per-request"]},
    "E8-nodelay":{"clients":200,"arrival":"uniform","arrival_seconds":10,"duration":3,"interval":1,"nodelay":[False,True]},
    "E5-reconnect":{"clients":100,"arrival":"uniform","arrival_seconds":10,"duration":5,"interval":1,"disconnect_rate":0.05},
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--models",nargs="+",choices=("async","threaded"),default=["async","threaded"])
    p.add_argument("--scenario",choices=(*SCENARIOS,"all"),default="all")
    p.add_argument("--repetitions",type=int,default=5)
    p.add_argument("--out",default="experiments/matrix")
    p.add_argument("--scale",type=float,default=1.0,help="scale scenario client counts and durations for smoke runs")
    a=p.parse_args()
    if a.repetitions<1 or a.scale<=0:p.error("repetitions and scale must be positive")
    selected=SCENARIOS if a.scenario=="all" else {a.scenario:SCENARIOS[a.scenario]}
    root=Path(a.out)
    for name,settings in selected.items():
        for model in a.models:
            levels=settings.get("levels",[settings["clients"]])
            for clients in levels:
                run_clients=max(1,int(clients*a.scale))
                out=root/name/model/str(run_clients)
                for mode in settings.get("modes",["persistent"]):
                    for nodelay in settings.get("nodelay",[False]):
                        variant=f"{mode}-nodelay-{int(nodelay)}"
                        mode_out=out/variant
                        command=[sys.executable,str(ROOT/"run_experiment.py"),"--model",model,"--clients",str(run_clients),"--repetitions",str(a.repetitions),"--arrival",settings["arrival"],"--arrival-seconds",str(max(.2,settings["arrival_seconds"]*a.scale)),"--duration",str(max(.2,settings["duration"]*a.scale)),"--interval",str(settings["interval"]),"--disconnect-rate",str(settings.get("disconnect_rate",0)),"--submit-spread",str(settings.get("submit_spread",0)),"--mode",mode,"--out",str(mode_out)]
                        if nodelay: command.append("--nodelay")
                        print(f"== {name}, {model}, {run_clients} students, {variant} ==",flush=True)
                        subprocess.run(command,cwd=ROOT,check=True)
    print(f"Matrix completed: {root.resolve()}")


if __name__=="__main__":main()
