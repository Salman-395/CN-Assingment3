"""Compare five asyncio and five thread-per-connection target-scale runs."""
import json
import statistics
from pathlib import Path

ROOT=Path(__file__).resolve().parent
EVIDENCE=ROOT/"labnet"/"evidence"
T95=2.776


def stats(values):
    mean=statistics.mean(values)
    half=T95*statistics.stdev(values)/(len(values)**.5)
    return {"mean":mean,"ci95_low":max(0.0,mean-half),"ci95_high":mean+half}


def main():
    models={}
    for model,seeds in (("async",range(12001,12006)),("threaded",range(13001,13006))):
        paths=[EVIDENCE/(f"scale-2000-uniform-seed{s}.json" if model=="async" else f"scale-2000-uniform-threaded-seed{s}.json") for s in seeds]
        runs=[json.loads(path.read_text(encoding="utf-8")) for path in paths]
        models[model]={
            "runs":len(runs),"students_per_run":2000,
            "errors_per_run":[r["totals"]["errors"] for r in runs],
            "submit_acks_per_run":[r["totals"]["submits"] for r in runs],
            "submit_ack_window_seconds":stats([r["submit_ack_window_seconds"] for r in runs]),
            "groups":{}
        }
        for group in ("campus","broadband","mobile"):
            vals={}
            for label,metric,pct in (("login_p95_ms","login_latency","p95_ms"),("save_p99_ms","save_latency","p99_ms"),("submit_p99_ms","submit_latency","p99_ms")):
                vals[label]=stats([r["groups"][group][metric][pct] for r in runs])
            models[model]["groups"][group]=vals
        group_rates=[]
        for group,count in (("campus",1000),("broadband",600),("mobile",400)):
            # Aggregate group output is divided by its configured cohort size.
            group_rates.append(statistics.mean(r["groups"][group]["results"]["saves"]/count for r in runs))
        models[model]["mean_saves_per_student_by_group"]={g:statistics.mean(r["groups"][g]["results"]["saves"]/n for r in runs) for g,n in (("campus",1000),("broadband",600),("mobile",400))}
        models[model]["jain_index_group_mean_saves_per_student"]=(sum(group_rates)**2)/(3*sum(x*x for x in group_rates))
    path=EVIDENCE/"model-comparison-5rep.json"
    path.write_text(json.dumps(models,indent=2),encoding="utf-8")
    lines=["# Five-run target-scale server comparison","","Both models ran five repetitions at 2,000 students (1,000 campus, 600 broadband, 400 mobile), with 60-second arrivals and synchronized five-second submissions. Intervals use Student t with df=4.","","| Model | Group | Login p95 ms mean (95% CI) | SAVE p99 ms mean (95% CI) | Submit p99 ms mean (95% CI) | ACK window seconds mean (95% CI) | Errors / run |","|---|---|---:|---:|---:|---:|---|"]
    for model,data in models.items():
        for group,g in data["groups"].items():
            win=data["submit_ack_window_seconds"]
            def f(item):return f"{item['mean']:.2f} ({item['ci95_low']:.2f}–{item['ci95_high']:.2f})"
            lines.append(f"| {model} | {group} | {f(g['login_p95_ms'])} | {f(g['save_p99_ms'])} | {f(g['submit_p99_ms'])} | {win['mean']:.3f} ({win['ci95_low']:.3f}–{win['ci95_high']:.3f}) | {data['errors_per_run']} |")
    lines += ["","## Group-level fairness proxy","","| Model | Jain index on mean saves per student across three groups |","|---|---:|"]
    for model,data in models.items():lines.append(f"| {model} | {data['jain_index_group_mean_saves_per_student']:.4f} |")
    lines += ["","This is a coarse group-level proxy, not an individual-student Jain index. Raw per-run measurements are `scale-2000-uniform-*-seed*.json`. These data describe this Docker Desktop host and the configured netem profiles; they are not a guarantee for production hardware.",""]
    md=ROOT/"docs"/"SERVER_MODEL_COMPARISON.md"; md.write_text("\n".join(lines),encoding="utf-8")
    print("\n".join(lines))


if __name__=="__main__":main()
