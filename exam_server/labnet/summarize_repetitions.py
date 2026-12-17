"""Summarize the five 2,000-student repetitions with t-based 95% CIs (df=4)."""
import json
import statistics
from pathlib import Path

HERE=Path(__file__).resolve().parent
FILES=[HERE/"evidence"/f"scale-2000-uniform-seed{seed}.json" for seed in (12001,12002,12003,12004,12005)]
T95_DF4=2.776


def ci(values):
    mean=statistics.mean(values)
    if len(values)<2:return {"mean":mean,"ci95_low":mean,"ci95_high":mean}
    half=T95_DF4*statistics.stdev(values)/(len(values)**.5)
    return {"mean":mean,"ci95_low":mean-half,"ci95_high":mean+half}


def main():
    runs=[json.loads(path.read_text(encoding="utf-8")) for path in FILES]
    summary={"repetitions":len(runs),"students_per_run":2000,"ci_method":"two-sided Student t interval, df=4","groups":{},"submits":{},"errors":{},"run_files":[p.name for p in FILES]}
    for group in ("campus","broadband","mobile"):
        summary["groups"][group]={}
        for kind,metric in (("login","login_latency"),("save","save_latency"),("submit","submit_latency")):
            for percentile in ("p95_ms","p99_ms"):
                vals=[run["groups"][group][metric][percentile] for run in runs]
                summary["groups"][group][f"{kind}_{percentile}"]=ci(vals)
    summary["submits"]["ack_window_seconds"]=ci([r["submit_ack_window_seconds"] for r in runs])
    summary["submits"]["acknowledged_per_run"]=[r["totals"]["submits"] for r in runs]
    summary["errors"]["per_run"]=[r["totals"]["errors"] for r in runs]
    summary["saves_per_run"]=[r["totals"]["saves"] for r in runs]
    path=HERE/"evidence"/"repetition-summary.json"
    path.write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__=="__main__":main()
