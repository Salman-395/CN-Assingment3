# Capacity model and measured comparison

`capacity_model.py` is a first-order calculator. It prints its assumptions and should be regenerated when experiment inputs change.

For 2,000 students arriving over 60 seconds:

- Login arrival rate: `λ_login = 2000 / 60 = 33.3 logins/s`.
- Saves every 30 seconds: `λ_save = 2000 / 30 = 66.7 saves/s`.
- 2,000 submissions in a 5-second window: `λ_submit = 2000 / 5 = 400 submits/s`.
- Example accept-queue occupancy if a connection waits 50 ms before accept: `L ≈ λW = 33.3 × 0.05 ≈ 1.7` during the steady 60-second login arrival model. This does not size for an instantaneous burst.
- At 100 ms average SAVE response time, Little's Law predicts `L_save ≈ 66.7 × 0.1 = 6.7` saves in flight. For a 1-second submission response, `L_submit ≈ 400` in flight.
- With 60 seconds in TIME_WAIT and 33.3 new connections/s, the simple estimate is about 2,000 TIME_WAIT sockets. At an example 28,232-port ephemeral range, the upper bound from this simplified model is about `28,232 / 60 ≈ 470 new connections/s per source address`.

These are estimates, not kernel observations. The 50 ms handshake residence time, 100 ms and 1 s request latencies, TIME_WAIT duration, and ephemeral port range must be replaced with the measured host values. Real queueing is not Poisson/M/M/1 in this workload: arrivals are synchronized, write commits are batched, client paths differ, and SQLite serializes durable writes.

## Five-run measurement summary

The five runs used asyncio, 2,000 clients split into 1,000 campus / 600 broadband / 400 mobile, uniform login arrivals over 60 seconds, 30-second autosaves, and a synchronized submit period. The database was on a Docker-managed Linux volume. The same scenario was repeated five times using the threaded model. Results and two-sided Student-t intervals (df=4) are in `SERVER_MODEL_COMPARISON.md` and `../labnet/evidence/model-comparison-5rep.json`.

| Measure | Five-run result | Target | Outcome |
|---|---:|---:|---|
| Login p95 by group | mean 28.8–31.2 ms | <2 s | met in this emulation |
| SAVE p99 by group | mean 36.7–38.4 ms | <1 s | met in this emulation |
| Submission ACK window | mean 5.014 s; 95% CI 5.001–5.028 s | all within 10 s | met |
| ACKed submissions | 2,000 in every run | 2,000 | met |
| Client errors | 0 in every run | <0.5% start failure | met in this configuration |

The five threaded runs also completed all 2,000 logins and submissions with zero errors; their mean submission ACK window was 5.015 seconds (95% CI 4.974–5.056). See the model comparison for per-group latency intervals. The faster E2 scenario used 2,000 logins over 10 seconds in five asyncio repetitions; it also completed without errors and group login p95 stayed below 0.51 seconds. E2 did not vary backlog values, so it does not establish which backlog is best.

These results cover the two server models under one primary scenario. They do not establish a production capacity recommendation or complete the required TCP tuning studies. The reported Jain value is group-level only.
