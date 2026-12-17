# Transport experiment guide

All network impairment and security probes belong only inside `exam-lab-isolated`. `labnet/lab.py` checks Docker's `Internal` flag before applying profiles or collecting evidence. Do not point these procedures at a campus or public network.

## Reproducible setup

From `exam_server/`:

```powershell
python labnet/lab.py up
python labnet/lab.py check
python labnet/lab.py profile campus
python labnet/lab.py profile broadband
python labnet/lab.py profile mobile
python labnet/lab.py capture
```

The server database uses a Docker-managed volume so Linux WAL/fsync behavior is not measured through a Windows bind mount. `docker compose down` stops and removes containers/network but retains the named database volume. For a clean database, remove that volume only when preserving its data is unnecessary.

## Per-experiment evidence checklist

| Experiment | Procedure | Capture and compare |
|---|---|---|
| E1 model | Run `experiment_matrix.py --scenario E1-ramp --repetitions 5`; select each server model | Throughput, login/save p95/p99, CPU/RAM, FD count, errors; note different VM resource limits |
| E2 backlog | Change listen backlog in controlled runs; capture before/after counters | `ss -lnt`, `nstat -az`, `/proc/net/netstat` ListenOverflows/ListenDrops, SYN_RECV count |
| E3 spike | Use synchronized hold-until and five-second submit spread; repeat flush policies | Per-client submit ACK time, loss/duplicates, p95/p99, fsync policy |
| E4 TIME_WAIT | Compare persistent and per-request modes at matched rates | `ss -ant state time-wait`, `/proc/net/sockstat`, client ephemeral range, connect errors |
| E5 recovery | Run 5% disconnect/reconnect with saved sequence numbers; hard-kill server between saves | ACK log against recovered database, reconnect delay, duplicates, recovery time |
| E6 paths | Run equal cohorts through the three configured netem paths | Group latency/goodput and Jain fairness; state that profiles approximate rather than reproduce real ISPs |
| E7 defense | Inside isolated lab only, compare SYN-cookie/sysctl configurations and bounded slow readers | `nstat`, SYN_RECV, listen drops, legitimate-client failures; document side effects |
| E8 tuning | Toggle TCP_NODELAY and buffer sizes under same workload | `tcpdump` packetization, RTT, retransmits, throughput and paper transfer time |

For every configuration, retain the command/configuration, random seed, server metrics CSV, raw client JSON/CSV, host/kernel/Docker versions, and a short note describing deviations. Use at least five seeds and calculate a two-sided 95% confidence interval. Smoke runs are debugging evidence only.

## Current captured evidence

- `../labnet/evidence/repetition-summary.json`: five asyncio repetitions, 2,000 students, 60-second arrivals, 30-second autosaves, synchronized five-second submissions.
- `../labnet/evidence/model-comparison-5rep.json`: five repetitions each for asyncio and threaded servers at target scale.
- `../labnet/evidence/timewait-5rep.json`: five per-request and five persistent-connection repetitions; client-side Linux TIME_WAIT deltas are recorded per run.
- `../labnet/evidence/server-nstat.txt`, `server-tcp-sysctl.txt`, `server-sockstat.txt`, and `e8-normal-exam-traffic.pcap`: kernel counters, queue-related counters, sysctl snapshot and normal exam TCP trace.
- `E2` 10-second burst summaries are in `E2_10_SECOND_BURST.md`.
- `../labnet/evidence/heterogeneous-smoke.json`: 10 clients on each netem path; exploratory only.
- `../labnet/evidence/slow-client-smoke.json`: 20 incomplete frames held for four seconds; established server sockets were 0/20/0 before/during/after.
- `../experiments/e4-smoke/`, `../experiments/e8-smoke/`: tiny connection reuse and TCP_NODELAY smoke outputs.

The E7 SYN-cookie comparison uses the bounded probe in `labnet/syn_probe.py`, limited to 2,048 SYN packets per run and guarded by an internal-network check in the procedure. It was run only in the instructor-approved internal lab; see `docs/E7_SYN_COOKIE_COMPARISON.md` for its settings and limits.
