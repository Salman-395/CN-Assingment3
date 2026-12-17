# E7 SYN-cookie comparison

The instructor-approved test ran only on `exam-lab-isolated` (Docker `Internal=true`). A client generated 1,024 SYN-only packets per repetition, rate-limited to 1,000 packets/second, from an unused source address in the lab subnet. The server application backlog and `tcp_max_syn_backlog` were both set to 64. Five repetitions were run with `tcp_syncookies=0` and five with `tcp_syncookies=1`. Each repetition was followed by 50 ordinary simulated students to check legitimate access. The server container was restarted between repetitions to reset its network counters and pending queue.

| Cookies | ListenDrops delta / run | SyncookiesSent delta / run | ListenOverflows delta / run | Legitimate results / run |
|---:|---:|---:|---:|---|
| Disabled (0) | 975 | 0 | 0 | 50/50 logged in and submitted; 0 errors |
| Enabled (1) | 0 | 959 | 0 | 50/50 logged in and submitted; 0 errors |

The server showed 49 and 65 `SYN_RECV` entries respectively at the snapshot (the saved `ss` row count includes its header). The comparison demonstrates the kernel behavior under this bounded synthetic SYN-only load: with cookies enabled, the kernel sent cookies instead of recording drops. It does not estimate Internet-scale attack capacity or behavior on the university network. The instructor has the signed undertaking; only the project’s blank template is present in this workspace.

Raw repetitions and per-run counter deltas: `labnet/evidence/e7-syn-cookie-5rep/cookies0-rep1.json` through `cookies0-rep5.json` and `cookies1-rep1.json` through `cookies1-rep5.json`. The packet generator is `labnet/syn_probe.py` and enforces a 2,048-packet maximum per run.
