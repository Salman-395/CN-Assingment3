# E2: 2,000 logins over 10 seconds

Five repetitions, asyncio model, default application backlog 256, isolated Docker network. This is the 10-second faster burst; the 60-second arrival configuration is summarized separately. Intervals use Student t, df=4.

| Client group | Login p95 ms mean (95% CI) | Login p99 ms mean (95% CI) | Errors across runs | Submits ACKed per run |
|---|---:|---:|---:|---:|
| campus | 350.48 (265.03–435.93) | 385.87 (301.44–470.29) | 0 | [1000, 1000, 1000, 1000, 1000] |
| broadband | 373.30 (291.75–454.84) | 426.79 (335.33–518.26) | 0 | [600, 600, 600, 600, 600] |
| mobile | 507.83 (369.63–646.04) | 1341.80 (1180.64–1502.96) | 0 | [400, 400, 400, 400, 400] |

All runs used 2,000 total clients and completed with zero errors. Raw run files are `scale-2000-uniform-async-seed14001.json` through seed14005.

## Application listen backlog comparison

To check whether the application listen backlog changed the 10-second login burst behavior, five additional 2,000-client runs were completed at backlog 128 and five at backlog 1,024. The asyncio server, arrival schedule, client groups, and other workload settings were held constant. Docker's lab network was verified as internal before each set. The container kernel snapshot reports `somaxconn=4096` and `tcp_max_syn_backlog=512`; these kernel queue settings were not varied. Intervals are two-sided Student t 95% CIs across five run-level percentiles (df=4).

| Application backlog | Campus login p95 ms (95% CI) | Broadband p95 ms (95% CI) | Mobile p95 ms (95% CI) | Submit ACK window s (95% CI) | Errors / submissions per run |
|---:|---:|---:|---:|---:|---:|
| 128 | 288.34 (233.62–343.05) | 288.11 (234.60–341.62) | 286.49 (228.01–344.96) | 10.695 (10.600–10.790) | 0 / 2,000 |
| 1,024 | 244.72 (147.46–341.99) | 255.81 (127.38–384.25) | 281.37 (99.62–463.12) | 10.740 (10.488–10.992) | 0 / 2,000 |

Both settings completed all logins and submissions without client errors. The intervals overlap substantially, so these runs do not establish a performance advantage for the larger backlog. Kernel queue counters were not recorded as before/after deltas for this comparison, and `somaxconn` was not varied. Raw results are `scale-2000-uniform-async-backlog128-seed15001.json` through seed15005 and `scale-2000-uniform-async-backlog1024-seed16001.json` through seed16005.

For an additional single-run check at each backlog, one more 2,000-client burst was bracketed by `nstat` snapshots. At both backlog 128 and 1,024, the deltas for `TcpExtListenOverflows`, `TcpExtListenDrops`, and `TcpExtSyncookiesSent` were zero. These two counter samples are supplementary observations, not five-run counter statistics. The before/after snapshots, actual sysctl settings, and client output are saved as `labnet/evidence/e2-backlog128-seed18002-*` and `e2-backlog1024-seed18001-*`.
