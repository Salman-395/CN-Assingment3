# E5 target-scale reconnect experiment

Five asyncio server runs used 2,000 clients per run. Client arrivals were spread over 10 seconds; each client ran for five seconds with a 5% simulated disconnect rate, one-second SAVE interval, 10-second heartbeat, and five-second submission spread. All traffic remained inside the Docker network verified as internal.

| Measure | Mean (95% CI, df=4) | Run values |
|---|---:|---|
| Reconnects | 406.8 (383.72–429.88) | 386, 406, 391, 425, 426 |
| TCP connections | 2,406.8 (2,383.72–2,429.88) | 2,386, 2,406, 2,391, 2,425, 2,426 |
| SAVE operations | 7,651.6 (7,239.53–8,063.67) | 7,295, 7,630, 7,387, 7,838, 8,108 |
| Submit ACK window (s) | 17.696 (17.255–18.137) | 17.585, 17.838, 18.007, 17.923, 17.126 |
| Client errors | 0 | 0 in every run |
| Submissions ACKed | 2,000 | 2,000 in every run |

This is a simulated client disconnect/reconnect test, not a server crash during a target-scale run. Hard-kill and persisted-ACK recovery were checked separately at smaller scale. Raw files: `labnet/evidence/e5-reconnect-2000-seed17001.json` through `seed17005.json`.
