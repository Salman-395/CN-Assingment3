# Assignment requirements and implementation status

This checklist separates working code from experiments that still need evidence. A feature being implemented does not mean its performance has been validated.

| Requirement | Implementation | Evidence / status |
|---|---|---|
| F1 protocol operations and server timer | `protocol.py`, both servers, `store.py` | Implemented; restart test verifies persisted deadline |
| F2 length-prefixed framing and partial reads | `protocol.py` | Unit checks cover fragmented header/body reads, zero-length frames, and oversized frames |
| F3 sessions and resume | Both servers, student client | Implemented; async resume and hard-kill resume checked |
| F4 idempotent SAVE/SUBMIT | `store.py` | SAVE retry/content conflict and repeated SUBMIT checked |
| F5 durable ACK | SQLite WAL, `synchronous=FULL`, group writer | Hard-kill check preserves acknowledged answer |
| F6 two concurrency models | `server_threaded.py`, `server_async.py` | Both tested with small local flows and five 2,000-client repetitions; comparison at `docs/SERVER_MODEL_COMPARISON.md` |
| F7 dead-peer handling | 30 s read timeout, 10 s simulated heartbeat | Implemented; full keep-alive versus heartbeat timing study pending |
| F8 overload and NAT behavior | `limits.py` | Pre-auth IP cap releases after authentication; per-session rate bucket; test NAT path at high concurrency |
| F9 observability | `metrics.py` | Shutdown CSV with counts and latency summaries; time-series/resource metrics pending |
| F10 load generator | `loadgen.py`, `labnet/run_scale.py` | Burst/uniform arrivals, autosave, heartbeat, reconnect/resume, per-request mode, submit window |
| E1 concurrency comparison | Both server models on target-scale scenario | Five 2,000-client runs per model complete; comparison at `docs/SERVER_MODEL_COMPARISON.md` |
| E2 start burst/backlog | Five 2,000-client runs over 10 s at each application backlog 128 and 1,024; one additional before/after counter sample at each | All runs completed with zero client errors; sampled deltas for ListenOverflows, ListenDrops, and SyncookiesSent were zero; `somaxconn` was held at 4096, not varied; see `docs/E2_10_SECOND_BURST.md` |
| E3 deadline spike/durability | Five-run 2,000-student deadline scenario per server model | All 2,000 submissions acknowledged per run; mean windows ~5.01 s for both models |
| E4 TIME_WAIT / port exhaustion | Persistent/per-request modes, Linux `ss` snapshots | Five 50-client repetitions per mode; 50 TIME_WAIT sockets/run persistent versus 250/run per-request; port-exhaustion rate study pending |
| E5 failure and recovery | Hard-kill test, retry simulator, five target-scale 2,000-client runs at 5% simulated disconnect rate | All target-scale runs ACKed 2,000 submissions with zero errors; mean 406.8 reconnects/run; hard-kill recovery remains small-scale; see `docs/E5_RECONNECT_TARGET.md` |
| E6 heterogeneous paths | Docker netem campus/broadband/mobile | Five 10-client repetitions per group; group-level Jain proxy saved; individual-level fairness pending |
| E7 security hardening | Bounded partial-frame probe and five repetitions per SYN-cookie setting in internal Docker network | With cookies off, 975 ListenDrops/run; with cookies on, 959 SyncookiesSent/run; 50/50 legitimate clients succeeded per run; see `docs/E7_SYN_COOKIE_COMPARISON.md` |
| E8 TCP tuning | TCP_NODELAY and five-run 200-client socket-buffer × congestion-control smoke matrix; normal-traffic pcap | All variants completed with zero client errors; intervals overlap and smoke scale is limited; per-variant packet-trace analysis remains; see `docs/E8_TUNING_SMOKE.md` |

## Remaining work before claiming full completion

1. Remaining evidence gaps are per-variant E8 packet-trace analysis, F7 measured dead-peer timing, F8 high-concurrency shared-NAT admission, and F9 time-series/resource metrics. E7 was run only in the internal Docker lab; the instructor has the signed undertaking.
2. Review `docs/FINAL_REPORT.docx`, fill in the group and member names, attach the instructor-held signed ethics undertaking, and complete the individual contribution statement.
3. Review and explain the code as a team; follow the course's AI-assistance disclosure policy.
