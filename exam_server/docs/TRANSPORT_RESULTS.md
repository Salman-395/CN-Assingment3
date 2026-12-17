# Transport evidence collected so far

All snapshots below were collected inside the Docker network `exam-lab-isolated`, whose Docker `Internal` flag was checked before the runs. The results describe a containerized Linux kernel and Docker bridge, not the university network.

## E2 queue and kernel snapshot

The 10-second E2 login run completed five repetitions of 2,000 clients with zero client errors. Group login p95 values are in `E2_10_SECOND_BURST.md`. Additional five-run sets used application listen backlogs 128 and 1,024 while the captured container kernel settings remained `net.core.somaxconn=4096` and `tcp_max_syn_backlog=512`. The comparison showed no clear performance difference; see `E2_10_SECOND_BURST.md`. The captured `TcpExtListenOverflows` and `TcpExtListenDrops` values were both zero after the earlier default-backlog run; no SYN cookies were sent or received in that snapshot. It does not prove there were no transient queue events. Kernel backlog variation and before/after counter deltas remain to be measured.

## E4 connection reuse and TIME_WAIT

Five repetitions used 50 clients per mode. Persistent mode created 50 TCP connections per run and 50 client-side TIME_WAIT sockets per run. Per-request mode created 250 connections and 250 TIME_WAIT sockets per run. After five runs, observed client-side totals were 250 versus 1,250 before entries expired. Neither mode had client errors. This supports the expected connection churn difference, but it was a low-volume smoke comparison and did not approach ephemeral-port exhaustion.

The kernel snapshot reported `tcp_fin_timeout=60`, `tcp_tw_reuse=2`, and `tcp_syncookies=1`. The TIME_WAIT experiment did not vary `tcp_fin_timeout`, so it does not support a claim that this setting shortens TIME_WAIT.

## E6 path and coarse fairness evidence

Five runs per group used 10 simulated clients each. The aggregate Jain index on mean saves per student across the three groups was 0.9999. This is a group-level proxy computed from aggregate saves, not the individual-client Jain index requested by the assignment. Per-client raw goodput collection is still needed for a proper fairness result.

## E8 packet evidence

`e8-normal-exam-traffic.pcap` contains a bounded capture of 10 clients performing normal exam protocol operations. TCP_NODELAY has five asyncio smoke repetitions at 20 clients; socket buffer and congestion-control variants have five 200-client repetitions each. Results are in `E8_TUNING_SMOKE.md`. Per-variant packetization, delayed ACK, receive-window, retransmission, and congestion-window analysis is still incomplete.

## Dead-peer settings (not yet measured)

The Linux snapshot reports keep-alive idle 7,200 seconds, interval 75 seconds, and 9 probes. The application simulator heartbeat interval is 10 seconds and the server read timeout is 30 seconds. These are configured values, not observed dead-peer detection times. A future test should blackhole a peer inside the lab and record detection time at both layers.

## Security experiment boundary

The bounded slow-reader probe held 20 partial frames for four seconds; server-established connection count moved from 0 to 20 to 0. The bounded SYN-cookie comparison and its limitations are documented in `E7_SYN_COOKIE_COMPARISON.md`; all packets targeted only the internal Docker lab.
