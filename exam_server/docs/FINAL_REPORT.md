# Transport-Layer Design, Load Testing, and Hardening of a Scalable Online-Exam Server

**COMSATS University**  
**CS-321 Computer Networks, Assignment 3**  
**Group members**  
Muhammad Salman Sharif, Registration SP25-BSE-157  
Syed Fawad Abbas, Registration SP25-BSE-122  
**Instructor:** Tahir Maqsood

<!-- pagebreak -->

## Executive summary

This report evaluates a Python TCP exam server designed for 2,000 simultaneous students. The project implements two server models, a framed application protocol, resumable sessions, durable answer storage, a configurable student simulator, and an internal-only Docker lab. The central design choice is to acknowledge a SAVE only after its SQLite transaction commits in WAL mode with `synchronous=FULL`. A short group-commit window reduces storage overhead while preserving the acknowledgement rule.

The strongest evidence is the repeated target-scale exam workload. Five asyncio runs and five thread-per-connection runs each served 2,000 simulated students. All runs acknowledged 2,000 final submissions with no client errors. The mean submission-acknowledgement window was 5.014 seconds for asyncio and 5.015 seconds for the threaded model, within the assignment's 10-second goal. In this Docker environment, asyncio also had lower SAVE p99 values than the threaded implementation, although intervals for the threaded measurements were wide. These results support asyncio as the current prototype choice; they do not identify a degradation threshold because a full 100-to-2,000-client ramp and resource time series were not captured.

Additional evidence includes 10-second login bursts at three application backlog settings, a five-run target-scale reconnect experiment, persistent versus per-request connection measurements, an isolated SYN-cookie comparison, and a small TCP buffer/congestion-control matrix. The bounded SYN test produced 975 listen drops per run with cookies disabled and 959 `SyncookiesSent` per run with cookies enabled. Fifty legitimate clients then logged in and submitted successfully after each setting. The 200-client TCP tuning smoke runs had zero errors, but their latency intervals overlap and they do not show a reliable winner.

The recommendation is to retain the asyncio server, persistent student connections, per-session request limits after authentication, a server-owned deadline, and durable acknowledgements. The findings are laboratory results, not production capacity guarantees. Per-variant packet analysis, dead-peer timing under a blackhole, full NAT admission stress, time-series resource usage, and individual-client fairness remain incomplete. The team should review the implementation and results, fill in group details, and include its signed contribution and ethics paperwork before submission.

## 1. Problem analysis and stakeholder needs

The assignment describes a mid-term exam with 2,000 students arriving over a short period, autosaving every 30 seconds, reconnecting after intermittent failures, and submitting near a common deadline. It also asks the server to tolerate slow clients and malicious or accidental overload. These demands compete. A strict per-IP cap can reject an entire computer lab behind one NAT address. Acknowledging every answer only after a durable disk commit protects correctness but adds latency. Longer timeouts help mobile users recover from temporary loss but keep idle connections and state alive for longer.

| Stakeholder | Main need | Design response and trade-off |
|---|---|---|
| Students | Fast login, reliable saves, recovery after disconnect | Persistent connections, sequence-numbered saves, resume tokens, and delayed ACK until commit; mobile behavior still needs a measured blackhole test |
| Invigilators and exam cell | Accurate deadline, exam integrity, one final submission | Server-owned deadline, idempotent SUBMIT, persisted submission state |
| IT security | Limit abuse and slow-client resource use | Connection cap, per-session token bucket, read timeout, bounded slow-frame probe; SYN defense compared only in the internal lab |
| Network administrators | Fair sharing and predictable queue behavior | Three-client-group lab and backlog/counter measurements; rate shaping and per-connection congestion traces are incomplete |
| University management | Operate on modest equipment | Prototype uses one Docker Desktop host; target results are specific to that host and not a production sizing guarantee |
| Helpdesk | Clear failures and recovery steps | Explicit LOGIN, SAVE, SUBMIT, and RESUME acknowledgements plus JSON logs; observability is a shutdown snapshot rather than a time series |

The priority order used in this prototype is correctness first, recovery second, and latency third. The system never intentionally reports a SAVE as successful before its committed storage transaction finishes. When the server reaches its connection or request limits, it rejects work instead of silently accepting an unbounded queue. The simulator retries and resumes, but its retry delay is a short random delay, not a production-grade exponential backoff policy.

## 2. Transport background

TCP presents an ordered byte stream, not a sequence of application messages. An application therefore needs its own framing. TCP connection setup uses a three-way handshake; before the final acknowledgement, the server retains half-open state in the `SYN_RECV` queue. After the handshake, completed connections wait in the accept queue until the application accepts them. Linux exposes separate controls for the listen backlog and the half-open queue, and `somaxconn` limits the userspace `listen()` backlog. The experiment measured these controls rather than treating the backlog argument as an unlimited queue [1], [8].

When a SYN is lost, TCP retransmits with a timeout that backs off. The assignment describes characteristic setup delays near 1, 3, and 7 seconds; these are retransmission timing observations to confirm on the host, not values measured in this project's queue experiment. RFC 6298 specifies the retransmission timer algorithm and its exponential backoff behavior [3]. This project did not deliberately drop client SYNs to measure the resulting setup-delay distribution.

TCP's TIME_WAIT state helps protect a connection's final sequence space from delayed segments and allows a final acknowledgement to be retransmitted. It is distinct from FIN_WAIT_2. On Linux, `tcp_fin_timeout` describes how long an orphaned FIN_WAIT_2 connection remains before abort; it is not a control for ordinary TIME_WAIT duration [8]. Our TIME_WAIT experiment counted client-side sockets but did not vary `tcp_fin_timeout`.

TCP keep-alives and application heartbeats serve different purposes. RFC 1122 requires keep-alive to be optional, disabled by default, and configurable; it also cautions against treating a single unanswered probe as proof that a peer is dead [2]. The captured Linux values were 7,200 seconds idle, 75 seconds between probes, and 9 probes. Those are kernel defaults observed in the container; the server does not enable `SO_KEEPALIVE` in its accepted sockets. By contrast, the simulator sends an application heartbeat every 10 seconds, and the server closes a connection after 30 seconds without data. That timeout is implemented, but blackhole detection was not measured.

Nagle's algorithm can coalesce short writes, while delayed ACK behavior can affect request-response applications. TCP_NODELAY disables Nagle on a socket; RFC 9293 calls for an application-visible way to disable it and notes the potential interaction with delayed acknowledgements [1]. Congestion control limits data in flight using a congestion window; the receiver also advertises a receive window. The effective send limit is constrained by both [4]. Small exam messages may not fill either window, so a buffer or congestion comparison with tiny payloads cannot predict the time to download a real exam paper. RFC 4987 describes SYN cookies as a way to avoid retaining normal per-connection state for half-open requests under queue pressure, with implementation-specific trade-offs [5].

## 3. System and protocol design

The system is divided into a load generator, a TCP framing layer, a server handler, an admission/rate-limit layer, and a durable store. The thread-per-connection and asyncio servers share the message protocol and storage implementation.

```text
 Student simulator(s)
        |
        | TCP byte stream: 4-byte network-order length + UTF-8 JSON
        v
 +----------------------+      +-------------------------+
 | server_threaded.py   |      | server_async.py         |
 | one worker/thread    |      | asyncio connection task |
 +----------+-----------+      +------------+------------+
            +-------------------------------+
                            |
            +---------------v----------------+
            | admission limits and sessions  |
            +---------------+----------------+
                            |
            +---------------v----------------+
            | SQLite WAL, FULL synchronous   |
            | 5 ms / 100-write group commit  |
            +--------------------------------+
```

Each message begins with a 4-byte unsigned, network-order payload length, followed by a JSON object. The maximum frame is 1 MiB. The protocol includes LOGIN, GET_PAPER, SAVE, HEARTBEAT, SUBMIT, and RESUME. LOGIN issues an unpredictable session token. SAVE carries a nonnegative client sequence number, question identifier, and answer. Repeating a sequence with identical content returns the stored result; repeating it with different content is rejected. RESUME returns the session's previously stored answers. Repeated SUBMIT is accepted idempotently.

```text
Client                         Server / store
  | -------- LOGIN -----------> | create session, set deadline if needed
  | <------ ACK + token ------- |
  | -------- GET_PAPER -------> |
  | <------ ACK + paper ------- |
  | -------- SAVE(seq=n) -----> | write and commit
  | <------ ACK(seq=n,time) --- | only after commit
  |       connection loss       |
  | -------- RESUME(token) ---> | load durable answers
  | <------ ACK + saves ------- |
  | -------- SUBMIT(seq) -----> | persist submitted state
  | <------ ACK + time -------- |
```

The server, not the client clock, supplies `remaining_seconds`. A session moves from unauthenticated to authenticated after LOGIN or RESUME. If its TCP connection ends, the durable session remains resumable. SUBMIT records a final state but does not erase previous answers. The timer deadline and answers are stored so a server restart cannot extend the exam or discard an acknowledged answer.

The admission design applies a loose pre-authentication connection count per source IP and releases that count after authentication. After LOGIN, a token bucket applies per session, not per NAT address. Defaults are a 2,500 connection cap and a 20-request/second rate with a burst of 40 per session. Idle reads time out after 30 seconds. An over-limit request receives an error; a connection beyond the cap is closed. This favors bounded resource use but does not yet have a large same-IP NAT stress result.

## 4. Implementation and testing approach

`protocol.py` encodes and decodes the framed messages. The two servers use the shared `Store` for sessions and answers. SQLite uses WAL mode with `synchronous=FULL`; a dedicated writer batches up to 100 queued writes or waits up to 5 ms before committing a batch. Each request waits for the writer result before the server sends its ACK. SQLite documents that in WAL mode FULL adds a synchronization at each commit to improve durability across power loss; this is why lower-latency alternatives were not chosen for acknowledged answers [6], [7].

The store serializes writes through one writer thread because SQLite has one WAL writer at a time. Reads can proceed while WAL commits continue, subject to SQLite's documented checkpoint behavior [6]. The database is held on a Docker-managed Linux volume so the test exercises the container's Linux storage path rather than a Windows bind mount. The project includes JSON request logs and a CSV metrics snapshot on shutdown. It does not yet maintain a graph-ready time series of CPU, memory, file descriptors, or queue lengths.

The load generator supports burst and uniform arrivals, periodic SAVE, heartbeats, random disconnects, resume, per-request connections, and synchronized submissions. Three Docker client containers represent the 50%, 30%, and 20% student cohorts. They provide multiple source addresses, but they do not reproduce every student behind a single campus NAT gateway. The project was tested with nine focused unit and integration checks: fragmented framing and invalid lengths, SAVE retry/conflict, repeated SUBMIT, async LOGIN/SAVE/RESUME, threaded LOGIN/SAVE, simulator behavior, metrics CSV, and acknowledged-save recovery after a hard kill. All nine passed.

## 5. Experimental setup and methodology

The lab uses Docker Desktop 4.103 with Docker Engine 29.10.2. The Linux container kernel reports `6.18.58.1-microsoft-standard-WSL2`; the server image uses Debian GNU/Linux 13 and Python 3.12. Docker exposed 8 CPUs and about 7.7 GiB of memory to the Linux engine. The Windows host is a Dell Latitude 5580 with about 15.9 GiB RAM. The container file-descriptor limit was 1,048,576. CPU, resident memory, and file-descriptor use were not sampled during the 2,000-client runs, so the assignment's resource-target row cannot be scored from these tests.

The topology contains one server plus campus, broadband, and mobile client containers on `exam-lab-isolated`, a Docker network with `Internal=true`. The lab controller checks this flag before its procedures. Path profiles are configured through Linux `netem` for delay/jitter/loss. Rate shaping with `tbf` or `htb` was not implemented. E6 is low-scale: the five runs for each group were executed one group at a time, rather than all three cohorts contending simultaneously. Its Jain value is only a group-level proxy and is not evidence of individual fairness or simultaneous path fairness.

The main target scenario uses 2,000 clients split 1,000/600/400, uniform arrivals over 60 seconds, 30-second saves, 10-second heartbeats, and submissions spread over five seconds. Five independent seeds were used per server model. E2 uses five 2,000-client arrivals over 10 seconds per tested application backlog. E5 uses 2,000 clients with a 5% simulated disconnect rate. E7 uses a strictly bounded SYN-only generator in the internal network. E8 buffer/congestion settings are 200-client smoke tests, not target-scale capacity runs. Unless stated otherwise, intervals are two-sided Student t 95% intervals over five run-level values with four degrees of freedom.

## 6. Results and analysis

### 6.1 Concurrency models and the deadline spike

Both server models completed five 2,000-student runs with all final submissions acknowledged and no client errors. The server reached the deadline workload with 2,000 submitted answers per run. The mean time from the first to the last submission acknowledgement was 5.014 seconds for asyncio and 5.015 seconds for the threaded server. Their confidence intervals overlap. Both met the assignment goal that every submission be acknowledged within 10 seconds.

| Model | Client group | Login p95 mean ms (95% CI) | SAVE p99 mean ms (95% CI) | Errors per run |
|---|---|---:|---:|---|
| Asyncio | Campus | 28.76 (26.58-30.94) | 36.65 (30.64-42.66) | 0, 0, 0, 0, 0 |
| Asyncio | Broadband | 31.17 (28.30-34.04) | 38.37 (32.42-44.32) | 0, 0, 0, 0, 0 |
| Asyncio | Mobile | 29.66 (25.05-34.28) | 38.19 (30.99-45.38) | 0, 0, 0, 0, 0 |
| Threaded | Campus | 31.10 (11.23-50.96) | 69.90 (0.00-159.60) | 0, 0, 0, 0, 0 |
| Threaded | Broadband | 31.41 (9.45-53.37) | 86.75 (0.00-219.12) | 0, 0, 0, 0, 0 |
| Threaded | Mobile | 34.22 (6.70-61.73) | 75.37 (0.00-172.89) | 0, 0, 0, 0, 0 |

The deadline results are nearly the same. Asyncio's SAVE p99 measurements were lower and more stable in this run set, but the threaded confidence intervals are broad. These measurements justify choosing asyncio for the next iteration, not claiming it always outperforms threads. The experiment did not test each model at 100, 500, and 1,000 clients, nor record per-model CPU and memory. It cannot show where either model begins to degrade.

### 6.2 Login burst and listen backlog

The original E2 test sent 2,000 logins over 10 seconds at the default application backlog of 256. Five runs completed with no errors; group login p95 means were 350 ms for campus, 373 ms for broadband, and 508 ms for mobile. Additional five-run sets used application backlogs 128 and 1,024. All 20 runs across the three settings logged in and submitted 2,000 students with zero errors.

| Application backlog | Campus login p95 ms (95% CI) | Broadband login p95 ms (95% CI) | Mobile login p95 ms (95% CI) | Submit ACK window s (95% CI) |
|---:|---:|---:|---:|---:|
| 128 | 288.34 (233.62-343.05) | 288.11 (234.60-341.62) | 286.49 (228.01-344.96) | 10.695 (10.600-10.790) |
| 256 | 350.48 (265.03-435.93) | 373.30 (291.75-454.84) | 507.83 (369.63-646.04) | Not reported in that summary |
| 1,024 | 244.72 (147.46-341.99) | 255.81 (127.38-384.25) | 281.37 (99.62-463.12) | 10.740 (10.488-10.992) |

The 128 and 1,024 intervals overlap substantially, so the results do not establish that one backlog is faster. The captured kernel settings were `somaxconn=4096` and `tcp_max_syn_backlog=512`; those kernel values were not varied. One additional burst at each application backlog was bracketed with `nstat` snapshots. The deltas for `ListenOverflows`, `ListenDrops`, and `SyncookiesSent` were zero in those two samples. They are useful observations but not five-run counter statistics, and a zero end-of-run delta cannot rule out transient queueing between samples.

At the 60-second target arrival, the mean login rate is `2,000/60 = 33.3 logins/s`. At the 10-second E2 arrival, it is `200 logins/s`. If a completed connection waited 50 ms in an accept queue, Little's Law gives estimated queue occupancy `L = lambda W = 200 x 0.05 = 10` during the 10-second uniform arrival; the same assumption at 60 seconds gives about 1.7. The 50 ms is an illustrative residence-time assumption, not a measured accept-queue wait. It does not represent an instantaneous synchronized burst.

### 6.3 Connection reuse and TIME_WAIT

Five repetitions compared 50 clients using persistent connections with per-request connections. Persistent mode used 50 TCP connections per run and left 50 client-side TIME_WAIT sockets per run. Per-request mode used 250 connections and left 250 client-side TIME_WAIT sockets per run. Neither mode reported client errors. Across five runs, the snapshots showed 250 versus 1,250 TIME_WAIT entries before they expired. This confirms that short-lived per-request connections increase handshake and TIME_WAIT work in this small experiment; it did not approach ephemeral-port exhaustion.

For scale context, a simple estimate with 2,000 new connections over 60 seconds gives 33.3 new connections per second. If TIME_WAIT lasts 60 seconds, Little's Law predicts around 2,000 TIME_WAIT sockets. For a hypothetical 28,232-port ephemeral range, the simple upper connection rate is `28,232/60 = 470 connections/s` per source address. The port range was not measured for this experiment, so this is an example calculation, not a measured limit. The Linux snapshot showed `tcp_fin_timeout=60`; the setting was not varied and does not set ordinary TIME_WAIT lifetime [8].

### 6.4 Disconnects, reconnects, and recovery

Five target-scale runs used 2,000 students with 5% simulated disconnects. Each run acknowledged 2,000 submissions with zero client errors. Reconnect counts were 386, 406, 391, 425, and 426, with a mean of 406.8 (95% CI 383.72-429.88). The mean submission acknowledgement window was 17.696 seconds (95% CI 17.255-18.137), reflecting the five-second submission spread together with the longer simulated workload timing. This test checks client reconnect/resume behavior under random link interruption; it is not a 2,000-client server crash test.

A separate hard-kill integration test saved an answer, killed the async server process, restarted it against the same database, and resumed the session. The acknowledged answer and remaining timer survived. That recovery check is one local scenario, not a statistical crash-recovery estimate. The server's storage policy is designed to avoid acknowledging data before commit, and the test confirms that behavior for the exercised case.

### 6.5 Heterogeneous paths and fairness

The project stores five 10-client observations for each of three client groups and reports a Jain index near 0.9999 based on group-average saves per student. This is a coarse aggregate. The script executed groups sequentially, so the result does not measure fairness while campus, broadband, and mobile cohorts compete at the same time. It is also not the individual-student Jain index. The three Docker groups are useful for separate path observations but do not reproduce the variety of real campus NAT, Wi-Fi, carrier, and uplink conditions.

### 6.6 Security behavior and side effects

The slow-reader probe held 20 partial frames open for four seconds inside the isolated lab. The server's established socket count changed from 0 to 20 and returned to 0 after the probe ended. The listener uses a 30-second read timeout, which bounds one form of idle connection retention, but this short probe does not prove safety under a much larger slow-client population.

The SYN-cookie comparison sent 1,024 SYN-only packets per run at a maximum of 1,000 packets per second from an unused source address inside the verified Docker subnet. Both the application backlog and `tcp_max_syn_backlog` were set to 64. Five runs were made with cookies disabled and five with cookies enabled. Each setting was followed by 50 ordinary clients.

| Setting | ListenDrops delta per run | SyncookiesSent delta per run | Legitimate clients per run |
|---|---:|---:|---|
| `tcp_syncookies=0` | 975 | 0 | 50/50 logged in and submitted; zero errors |
| `tcp_syncookies=1` | 0 | 959 | 50/50 logged in and submitted; zero errors |

With cookies disabled, the pending SYN queue filled and the remaining SYNs were counted as drops. With cookies enabled, the kernel sent cookies rather than counting these drops. In this small lab trial, the legitimate follow-up group succeeded under both settings. Linux describes SYN cookies as a fallback for SYN queue overflow, not a substitute for tuning a server that is overloaded by legitimate traffic [8]. The RFC discussion also describes trade-offs in TCP option state and implementation behavior [5]. The test cannot establish how a production edge, firewall, or larger Internet attack would behave.

The admission policy is NAT-aware in code: it applies a generous source-IP limit before authentication and then uses per-session request buckets. The unit test checks that authenticating one connection releases that IP count and that independent sessions receive separate buckets. The target-scale clients are split across three container source addresses, not thousands of clients sharing one source address. High-concurrency shared-NAT admission remains to be measured.

### 6.7 TCP_NODELAY, buffers, and congestion control

The TCP_NODELAY matrix has five 20-client asyncio smoke repetitions per setting, plus one threaded comparison. A separate 200-client smoke matrix crossed OS-default socket buffers with requested 65,536-byte send and receive buffers, and `cubic` with `reno`. Each of the 20 runs completed 200 logins and 200 submissions with zero errors.

| Congestion control | Requested send/receive buffer | Login p95 mean ms (95% CI) |
|---|---:|---:|
| cubic | OS defaults | 307.93 (107.89-507.97) |
| cubic | 65,536 bytes | 352.09 (175.61-528.57) |
| reno | OS defaults | 383.67 (202.44-564.90) |
| reno | 65,536 bytes | 255.10 (146.33-363.88) |

The intervals overlap substantially, and this 200-client workload used small protocol messages over the Docker bridge. It did not emulate a large paper download, bandwidth-limited mobile uplink, or significant packet loss. The only saved packet capture is a bounded trace of normal exam operations; packetization, retransmissions, receive-window behavior, and congestion-window evolution were not analyzed separately for the four variants. These results do not justify preferring Reno, cubic, or larger buffers for production.

## 7. Analytical capacity model and comparison

The target arrival and request rates are:

| Workload | Calculation | Rate |
|---|---|---:|
| Login over 60 seconds | `2,000 / 60` | 33.3 logins/s |
| Login over 10 seconds | `2,000 / 10` | 200 logins/s |
| SAVE every 30 seconds | `2,000 / 30` | 66.7 saves/s |
| SUBMIT over five seconds | `2,000 / 5` | 400 submissions/s |

For the five-run target workload, the pooled measured mean SAVE response time was 13.05 ms for asyncio and 13.77 ms for the threaded model. Applying Little's Law to the steady SAVE rate gives estimated in-flight SAVEs of `66.7 x 0.01305 = 0.87` for asyncio and `66.7 x 0.01377 = 0.92` for the threaded server. These are estimates from the measured mean response times; the load generator did not record an instantaneous server-side queue length for comparison. The observed deadline completion rate was about `2,000/5.014 = 399` acknowledgements per second for asyncio and `2,000/5.015 = 399` for the threaded server, consistent with the 400/s deadline target to the precision of these runs.

An M/M/1 approximation would need a standalone service rate and independent Poisson arrivals. Neither assumption fits this system well: arrivals include deliberate synchronization, saves are grouped into short SQLite transactions, clients have distinct paths, and SQLite serializes its writes. We therefore use measured response time and the 5 ms/100-write batching policy as the more defensible first-order check. The primary workload had SAVE p99 values below 87 ms in the reported model/group means, far below the 1-second goal. It does not measure the storage service rate at saturation or predict where latency rises sharply.

For the SYN queue, the ordinary 60-second arrival averages 33.3 logins/s and the 10-second burst averages 200/s. Queue occupancy depends on how long a half-open request remains outstanding, not just the total student count. At the measured default `tcp_max_syn_backlog=512`, a 200/s arrival rate would fill 512 entries only if half-open residence approached 2.56 seconds with no successful completions. That is a capacity illustration, not a measured SYN_RECV residence time; the SYN-cookie test intentionally used a smaller limit of 64 and produced a controlled queue overflow.

The storage policy trades a small batching delay and commit cost for durable ACK semantics. SQLite documents that FULL synchronous mode in WAL adds a synchronization at commit; the crash test supports the selected correctness behavior [6], [7]. The experiments do not compare FULL against a weaker policy, because acknowledging data before a durable commit would violate the stated requirement.

## 8. Recommended configuration and trade-offs

| Stakeholder | Recommendation | Evidence and remaining uncertainty |
|---|---|---|
| Students | Keep persistent connections, 30-second idle read timeout, 10-second simulator heartbeats, and token-based resume | The 2,000-client runs completed without errors; dead-peer blackhole timing and real carrier NAT idle behavior remain unmeasured |
| Exam cell | Keep server-owned deadlines, sequence-numbered saves, idempotent submission, and ACK-after-commit | All target-scale submissions were acknowledged within the 10-second goal; hard-kill durability passed a local recovery test |
| IT security | Keep session rate buckets, loose pre-auth IP cap, slow-client timeout, and syncookies enabled as a kernel fallback | The bounded internal SYN comparison showed expected kernel counter changes; high-rate production capacity was not tested |
| Network team | Begin with backlog 256 and current kernel defaults; avoid increasing buffers without paper-download evidence | Backlog and buffer smoke intervals overlap; per-variant receive-window and congestion traces are missing |
| Management | Use asyncio as the prototype model for the next review and measure CPU, memory, and file descriptors before selecting hardware | Asyncio had lower SAVE p99 values in this 2,000-client run set; no concurrency ramp or resource series supports a hard capacity limit |
| Helpdesk | Explain retries as resume from the last acknowledged answer, and distinguish a timeout from a rejected rate-limited request | The protocol and JSON errors are explicit; no user-facing client GUI usability test was performed |

The recommended baseline is asyncio, persistent student connections, application backlog 256, `somaxconn=4096`, `tcp_max_syn_backlog=512`, Linux syncookies enabled, 30-second read timeout, 10-second client heartbeat, and SQLite WAL with FULL synchronous group commits (up to 5 ms or 100 writes per batch). The buffer and congestion-control experiments do not show a clear reason to override the OS default. This is a reproducible prototype baseline for this host, not a universal production configuration.

## 9. Ethical considerations, limitations, and lessons

All attack-style traffic in this report was sent only on `exam-lab-isolated`, after checking Docker's `Internal` flag. The SYN generator limits a run to 2,048 packets. The instructor has the signed undertaking; the copy available in the project folder is an unsigned template and must not be mistaken for the signed form. No packets were sent to a university, production, or public network.

The primary limits are the single Windows laptop with a Docker Desktop Linux VM, the lack of CPU/memory/file-descriptor time series, incomplete bandwidth shaping, low-scale E4/E6/E8 tests, sequential E6 path runs, and incomplete E8 packet-trace analysis. The container's 8 CPUs and 7.7 GiB are engine allocations, not a record of actual server consumption. Client-side timing also includes simulator scheduling and Docker bridge behavior. The test workload's small sample paper does not reproduce large exam downloads.

Three lessons shaped the design. First, framing and idempotency must be tested before scaling: TCP fragmentation is routine, and a lost ACK must not create a second answer. Second, durability claims require an explicit acknowledgement rule and a crash-recovery check. Third, a clean latency result is not a complete network analysis: queue counters, socket state, retransmissions, resource use, and packet captures answer different questions. The work should be extended with those measurements before any live deployment.

## 10. References and tool declaration

[1] W. Eddy, Ed., “Transmission Control Protocol (TCP),” RFC 9293, Internet Engineering Task Force, Aug. 2022. https://www.rfc-editor.org/rfc/rfc9293.html

[2] R. Braden, Ed., “Requirements for Internet Hosts - Communication Layers,” RFC 1122, Internet Engineering Task Force, Oct. 1989. https://www.rfc-editor.org/rfc/rfc1122.html

[3] V. Paxson, M. Allman, J. Chu, and M. Sargent, “Computing TCP's Retransmission Timer,” RFC 6298, Internet Engineering Task Force, Jun. 2011. https://www.rfc-editor.org/rfc/rfc6298.html

[4] M. Allman, V. Paxson, and E. Blanton, “TCP Congestion Control,” RFC 5681, Internet Engineering Task Force, Sep. 2009. https://www.rfc-editor.org/rfc/rfc5681.html

[5] W. Eddy, “TCP SYN Flooding Attacks and Common Mitigations,” RFC 4987, Internet Engineering Task Force, Aug. 2007. https://www.rfc-editor.org/rfc/rfc4987.html

[6] SQLite Project, “Write-Ahead Logging.” https://www.sqlite.org/wal.html

[7] SQLite Project, “PRAGMA synchronous.” https://www.sqlite.org/pragma.html#pragma_synchronous

[8] Linux Kernel Documentation, “IP Sysctl.” https://www.kernel.org/doc/html/latest/networking/ip-sysctl.html

OpenAI Codex assisted with implementation debugging, experiment orchestration, and preparation of this report. The project group must review the code, verify every reported result against the retained JSON and counter files, add its actual member names and contributions, and follow the course's AI disclosure rules. The supplied reference project was inspected for coverage ideas; its source code was not copied into this implementation.
