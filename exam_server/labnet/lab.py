"""Manage and inspect the isolated internal Docker lab; no attack traffic is generated."""
import argparse
import json
import subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
COMPOSE=["docker","compose","-f",str(HERE/"docker-compose.yml")]
PROFILES={
    "campus":["delay","2ms","loss","0%"],
    "broadband":["delay","15ms","loss","0.1%"],
    "mobile":["delay","60ms","20ms","distribution","normal","loss","2%"],
}


def run(args,check=True,capture=False):
    return subprocess.run(args,check=check,text=True,capture_output=capture)


def ensure_internal():
    networks=json.loads(run(["docker","network","inspect","exam-lab-isolated"],capture=True).stdout)
    if not networks or not networks[0].get("Internal"):
        raise SystemExit("Refusing: exam-lab-isolated is not marked internal")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("up"); sub.add_parser("down"); sub.add_parser("check"); sub.add_parser("capture")
    profile=sub.add_parser("profile"); profile.add_argument("group",choices=PROFILES)
    a=p.parse_args()
    if a.action=="up":
        run(COMPOSE+["up","-d","--build"])
        networks=json.loads(run(["docker","network","inspect","exam-lab-isolated"],capture=True).stdout)
        if not networks or not networks[0].get("Internal"):
            run(COMPOSE+["down"],check=False)
            raise SystemExit("Refusing to start: Docker network is not internal")
        print("Lab started on an internal-only network.")
    elif a.action=="down":
        run(COMPOSE+["down"])
    elif a.action=="profile":
        ensure_internal()
        target=f"exam-lab-{a.group}"
        run(["docker","exec",target,"tc","qdisc","replace","dev","eth0","root","netem",*PROFILES[a.group]])
        print(f"Applied {a.group} delay/loss profile to {target}")
    elif a.action=="check":
        result=run(["docker","network","inspect","exam-lab-isolated"],capture=True)
        networks=json.loads(result.stdout)
        if not networks or not networks[0].get("Internal"):
            raise SystemExit("Refusing: exam-lab-isolated is not marked internal")
        print("Docker network is internal (no external routing).")
        run(COMPOSE+["ps"])
    elif a.action=="capture":
        ensure_internal()
        out=HERE/"evidence"; out.mkdir(exist_ok=True)
        for name,container in (("server","exam-lab-server"),("campus","exam-lab-campus"),("broadband","exam-lab-broadband"),("mobile","exam-lab-mobile")):
            for command,label in ((["ss","-s"],"ss.txt"),( ["cat","/proc/net/sockstat"],"sockstat.txt"),(["ip","-s","link","show","eth0"],"link.txt"),(["nstat","-az"],"nstat.txt"),(["sh","-c","for k in tcp_syncookies tcp_max_syn_backlog tcp_fin_timeout tcp_tw_reuse tcp_keepalive_time tcp_keepalive_intvl tcp_keepalive_probes; do printf '%s=' \"$k\"; cat /proc/sys/net/ipv4/$k 2>/dev/null || echo unavailable; done; printf 'net.core.somaxconn='; cat /proc/sys/net/core/somaxconn 2>/dev/null || echo unavailable"],"tcp-sysctl.txt")):
                result=run(["docker","exec",container,*command],check=False,capture=True)
                (out/f"{name}-{label}").write_text(result.stdout+result.stderr,encoding="utf-8")
        print(f"Saved kernel snapshots under {out}")


if __name__=="__main__":main()
