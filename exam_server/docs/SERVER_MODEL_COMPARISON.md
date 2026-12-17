# Five-run target-scale server comparison

Both models ran five repetitions at 2,000 students (1,000 campus, 600 broadband, 400 mobile), with 60-second arrivals and synchronized five-second submissions. Intervals use Student t with df=4.

| Model | Group | Login p95 ms mean (95% CI) | SAVE p99 ms mean (95% CI) | Submit p99 ms mean (95% CI) | ACK window seconds mean (95% CI) | Errors / run |
|---|---|---:|---:|---:|---:|---|
| async | campus | 28.76 (26.58–30.94) | 36.65 (30.64–42.66) | 65.24 (21.13–109.34) | 5.014 (5.001–5.028) | [0, 0, 0, 0, 0] |
| async | broadband | 31.17 (28.30–34.04) | 38.37 (32.42–44.32) | 64.98 (20.97–108.99) | 5.014 (5.001–5.028) | [0, 0, 0, 0, 0] |
| async | mobile | 29.66 (25.05–34.28) | 38.19 (30.99–45.38) | 62.50 (20.47–104.52) | 5.014 (5.001–5.028) | [0, 0, 0, 0, 0] |
| threaded | campus | 31.10 (11.23–50.96) | 69.90 (0.00–159.60) | 100.17 (22.90–177.44) | 5.015 (4.974–5.056) | [0, 0, 0, 0, 0] |
| threaded | broadband | 31.41 (9.45–53.37) | 86.75 (0.00–219.12) | 104.10 (28.05–180.15) | 5.015 (4.974–5.056) | [0, 0, 0, 0, 0] |
| threaded | mobile | 34.22 (6.70–61.73) | 75.37 (0.00–172.89) | 98.20 (14.26–182.14) | 5.015 (4.974–5.056) | [0, 0, 0, 0, 0] |

## Group-level fairness proxy

| Model | Jain index on mean saves per student across three groups |
|---|---:|
| async | 1.0000 |
| threaded | 1.0000 |

This is a coarse group-level proxy, not an individual-student Jain index. Raw per-run measurements are `scale-2000-uniform-*-seed*.json`. These data describe this Docker Desktop host and the configured netem profiles; they are not a guarantee for production hardware.
