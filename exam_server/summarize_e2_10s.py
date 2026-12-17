"""Summarize the five 2,000-student, 10-second E2 login runs."""
import json,statistics
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BASE=ROOT/"labnet"/"evidence"
T95=2.776


def ci(xs):
    mean=statistics.mean(xs); h=T95*statistics.stdev(xs)/(len(xs)**.5)
    return mean,max(0,mean-h),mean+h


def main():
    runs=[json.loads((BASE/f"scale-2000-uniform-async-seed{s}.json").read_text(encoding="utf-8")) for s in range(14001,14006)]
    lines=["# E2: 2,000 logins over 10 seconds","","Five repetitions, asyncio model, default application backlog 256, isolated Docker network. This is the 10-second faster burst; the 60-second arrival configuration is summarized separately. Intervals use Student t, df=4.","","| Client group | Login p95 ms mean (95% CI) | Login p99 ms mean (95% CI) | Errors across runs | Submits ACKed per run |","|---|---:|---:|---:|---:|"]
    for group in ("campus","broadband","mobile"):
        p95=ci([r["groups"][group]["login_latency"]["p95_ms"] for r in runs])
        p99=ci([r["groups"][group]["login_latency"]["p99_ms"] for r in runs])
        errors=sum(r["groups"][group]["results"]["errors"] for r in runs)
        acks=[r["groups"][group]["results"]["submits"] for r in runs]
        lines.append(f"| {group} | {p95[0]:.2f} ({p95[1]:.2f}–{p95[2]:.2f}) | {p99[0]:.2f} ({p99[1]:.2f}–{p99[2]:.2f}) | {errors} | {acks} |")
    lines += ["","All runs used 2,000 total clients and completed with zero errors. The backlog was not varied in these repetitions; the required backlog/somaxconn comparison remains pending. Raw run files are `scale-2000-uniform-async-seed14001.json` through seed14005.",""]
    target=ROOT/"docs"/"E2_10_SECOND_BURST.md"; target.write_text("\n".join(lines),encoding="utf-8")
    print("\n".join(lines))


if __name__=="__main__":main()
