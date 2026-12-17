# E8 socket buffer and congestion-control smoke comparison

Five repetitions per variant used 200 simulated clients, the asyncio server, a two-second uniform arrival, and an internal Docker network. The four variants crossed OS-default socket buffers (`SO_RCVBUF`/`SO_SNDBUF` unset) with requested 65,536-byte buffers, and Linux `cubic` with `reno` congestion control. Every run logged in all 200 clients, acknowledged 200 submissions, and recorded zero errors. Intervals are two-sided Student t 95% CIs over five run-level login p95 values (df=4).

| Congestion control | Requested socket buffers | Login p95 mean ms (95% CI) | Client errors / submissions across five runs |
|---|---:|---:|---:|
| cubic | OS defaults | 307.93 (107.89–507.97) | 0 / 1,000 |
| cubic | 65,536 bytes send and receive | 352.09 (175.61–528.57) | 0 / 1,000 |
| reno | OS defaults | 383.67 (202.44–564.90) | 0 / 1,000 |
| reno | 65,536 bytes send and receive | 255.10 (146.33–363.88) | 0 / 1,000 |

The confidence intervals overlap substantially; this small 200-client smoke comparison does not establish that any setting is faster. Raw JSON is in `labnet/evidence/e8-tuning-smoke/`. The existing packet capture contains ordinary exam traffic, but per-variant packetization, retransmission, congestion-window, and transfer-time analysis remains incomplete. Do not present these smoke results as a 2,000-client capacity result.
