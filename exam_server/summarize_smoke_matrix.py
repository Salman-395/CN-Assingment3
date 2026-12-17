"""Create honest summaries for the additional five-repetition smoke matrix."""
import json
import statistics
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BASE=ROOT/"experiments"/"five-config-smoke"
T95_DF4=2.776


def interval(values):
    mean=statistics.mean(values)
    half=T95_DF4*statistics.stdev(values)/(len(values)**.5) if len(values)>1 else 0
    return mean,mean-half,mean+half


def fmt_ci(values,digits=2):
    m,lo,hi=interval(values)
    return f"{m:.{digits}f} ({lo:.{digits}f}–{hi:.{digits}f})"


def main():
    files=sorted(BASE.rglob("*.json"))
    groups={}
    for path in files:
        run=json.loads(path.read_text(encoding="utf-8"))
        rel=path.relative_to(BASE)
        key=" / ".join(rel.parts[:-1])
        groups.setdefault(key,[]).append(run)
    lines=["# Additional five-repetition smoke configurations","",
           "These are measured local runs, not fabricated values. They use only 10–20 simulated students (10% smoke scale), the asyncio server, and five seeds per variant. They are useful for checking scenario behavior but do not meet the 2,000-student capacity target.","",
           "95% intervals below use a two-sided Student t interval with df=4 across the five run-level percentiles. Latencies are milliseconds.","",
           "| Configuration | Runs | Errors (total) | Connections / run (mean) | Login p95 mean (95% CI) | SAVE p99 mean (95% CI) | Submit ACK window mean (95% CI) |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for key,runs in groups.items():
        logins=[r["login_latency"]["p95_ms"] for r in runs]
        saves=[r["save_latency"]["p99_ms"] for r in runs]
        windows=[r["submit_ack_window_seconds"] for r in runs]
        errors=sum(r["results"]["errors"] for r in runs)
        conns=statistics.mean(r["results"]["connections"] for r in runs)
        lines.append(f"| {key} | {len(runs)} | {errors} | {conns:.1f} | {fmt_ci(logins)} | {fmt_ci(saves)} | {fmt_ci(windows,3)} |")
    lines += ["","Raw JSON files are stored beside this summary under `experiments/five-config-smoke/`. The scenario scale, seed, and server TCP_NODELAY setting are recorded in each JSON file.",""]
    output="\n".join(lines)
    target=ROOT/"docs"/"ADDITIONAL_CONFIG_RESULTS.md"
    target.write_text(output,encoding="utf-8")
    print(output)


if __name__=="__main__":main()
