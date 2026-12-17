"""Repeatable local load runs for comparing the two server implementations.

Example: python run_experiment.py --model async --clients 200 --repetitions 5 --arrival uniform
Only targets a server on this machine; security stress runs belong in an isolated lab.
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        return sock.getsockname()[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",choices=("threaded","async"),required=True)
    p.add_argument("--clients",type=int,default=100)
    p.add_argument("--repetitions",type=int,default=5)
    p.add_argument("--arrival",choices=("burst","uniform"),default="uniform")
    p.add_argument("--arrival-seconds",type=float,default=10)
    p.add_argument("--duration",type=float,default=10)
    p.add_argument("--interval",type=float,default=2)
    p.add_argument("--disconnect-rate",type=float,default=0)
    p.add_argument("--mode",choices=("persistent","per-request"),default="persistent")
    p.add_argument("--nodelay",action="store_true")
    p.add_argument("--submit-spread",type=float,default=0)
    p.add_argument("--out",default="experiments/runs")
    args=p.parse_args()
    if args.clients<1 or args.repetitions<1: p.error("clients and repetitions must be positive")
    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    for rep in range(1,args.repetitions+1):
        port=free_port(); seed=rep*1009
        db=out/f"{args.model}-rep{rep}.db"; metrics=out/f"{args.model}-rep{rep}-metrics.csv"
        server=ROOT/("server_async.py" if args.model=="async" else "server_threaded.py")
        server_command=[sys.executable,str(server),"--host","127.0.0.1","--port",str(port),"--db",str(db),"--metrics",str(metrics)]
        if args.nodelay: server_command.append("--nodelay")
        proc=subprocess.Popen(server_command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,cwd=ROOT)
        try:
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                if proc.poll() is not None: raise RuntimeError(f"server exited in repetition {rep}")
                try:
                    with socket.create_connection(("127.0.0.1",port),timeout=.2): break
                except OSError: time.sleep(.05)
            else: raise TimeoutError("server did not become ready")
            command=[sys.executable,str(ROOT/"loadgen.py"),"--host","127.0.0.1","--port",str(port),"--clients",str(args.clients),"--duration",str(args.duration),"--interval",str(args.interval),"--arrival",args.arrival,"--arrival-seconds",str(args.arrival_seconds),"--disconnect-rate",str(args.disconnect_rate),"--submit-spread",str(args.submit_spread),"--mode",args.mode,"--seed",str(seed)]
            result=subprocess.run(command,capture_output=True,text=True,timeout=max(60,args.duration+args.arrival_seconds+30),cwd=ROOT)
            if result.returncode: raise RuntimeError(result.stderr or result.stdout)
            parsed=json.loads(result.stdout)
            parsed["experiment"]={"server_model":args.model,"tcp_nodelay":args.nodelay,"connection_mode":args.mode,"repetition":rep,"seed":seed}
            path=out/f"{args.model}-rep{rep}.json"
            path.write_text(json.dumps(parsed,indent=2),encoding="utf-8")
            print(f"{rep}/{args.repetitions}: {path}")
        finally:
            if proc.poll() is None: proc.kill(); proc.wait(timeout=5)
        time.sleep(.2)
    print(f"Completed {args.repetitions} repetitions; outputs: {out.resolve()}")


if __name__=="__main__": main()
