# Additional five-repetition smoke configurations

These are measured local runs, not fabricated values. They use only 10–20 simulated students (10% smoke scale), the asyncio server, and five seeds per variant. They are useful for checking scenario behavior but do not meet the 2,000-student capacity target.

95% intervals below use a two-sided Student t interval with df=4 across the five run-level percentiles. Latencies are milliseconds.

| Configuration | Runs | Errors (total) | Connections / run (mean) | Login p95 mean (95% CI) | SAVE p99 mean (95% CI) | Submit ACK window mean (95% CI) |
|---|---:|---:|---:|---:|---:|---:|
| E2-burst / async / 20 / persistent-nodelay-0 | 5 | 0 | 20.0 | 66.95 (46.47–87.43) | 42.80 (23.45–62.16) | 0.037 (0.010–0.064) |
| E4-reuse / async / 10 / per-request-nodelay-0 | 5 | 0 | 50.0 | 31.60 (27.97–35.23) | 27.40 (22.35–32.45) | 0.839 (0.759–0.919) |
| E4-reuse / async / 10 / persistent-nodelay-0 | 5 | 0 | 10.0 | 31.38 (24.22–38.54) | 30.01 (27.87–32.15) | 0.866 (0.807–0.924) |
| E5-reconnect / async / 10 / persistent-nodelay-0 | 5 | 0 | 10.6 | 36.80 (28.89–44.70) | 27.03 (25.98–28.09) | 1.079 (0.394–1.764) |
| E8-nodelay / async / 20 / persistent-nodelay-0 | 5 | 0 | 20.0 | 36.81 (30.81–42.82) | 28.99 (20.26–37.71) | 0.858 (0.791–0.924) |
| E8-nodelay / async / 20 / persistent-nodelay-1 | 5 | 0 | 20.0 | 34.41 (30.84–37.97) | 31.44 (30.28–32.59) | 0.853 (0.818–0.889) |

Raw JSON files are stored beside this summary under `experiments/five-config-smoke/`. The scenario scale, seed, and server TCP_NODELAY setting are recorded in each JSON file.
