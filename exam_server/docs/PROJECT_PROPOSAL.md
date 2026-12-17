# Project Proposal: Scalable Online-Exam Server

**COMSATS University**  
**CS-321 Computer Networks, Assignment 3**  
**Muhammad Salman Sharif, Registration SP25-BSE-157**  
**Syed Fawad Abbas, Registration SP25-BSE-122**  
**Instructor: Tahir Maqsood**

## Project goal

We propose to build and evaluate a TCP-based online-exam server for a timed mid-term exam with up to 2,000 concurrent students. The system must accept a short login burst, keep answers durable, resume sessions after connection loss, and finish a deadline submission spike without losing acknowledged work. It must also handle students sharing a NAT address and limit resource use from idle or misbehaving clients.

The project will compare a thread-per-connection server with an asyncio server. A configurable client simulator and an internal Docker lab will generate repeatable workloads and capture transport-layer behavior. The final recommendation will be based on measured results and a first-order capacity model, with deviations from a real exam network stated clearly.

## Stakeholders and requirements

| Stakeholder | Priority | Conflict to manage |
|---|---|---|
| Students | Quick login, recoverable sessions, no lost saved answers | Strict per-IP limits and short timeouts can reject or disconnect students behind NAT or on mobile links |
| Exam cell and invigilators | Accurate deadline, exam integrity, reliable final submission | Durable disk writes and duplicate prevention can add latency |
| IT security | Limit floods, slow clients, and abusive request rates | Aggressive defenses can block legitimate clients |
| Network administrators | Predictable uplink use and fair sharing | Large buffers and excess connections can increase queueing |
| University management | Modest hardware and clear operating cost | Additional capacity is useful only when measurements justify it |
| Helpdesk | Understandable failures and recovery steps | Complex retry behavior is difficult to explain and diagnose |

The design will prioritize correctness and recovery before latency. A SAVE will be acknowledged only after its durable transaction completes. Login limits will be generous per source IP before authentication, then apply per session token so one busy NAT group does not share a single request bucket.

## Proposed architecture

```text
Student clients: campus / broadband / mobile
          |
          | TCP: 4-byte length + JSON message
          v
  +-----------------------------+
  | Threaded server | Async server|
  +---------------+-------------+
                  |
        Sessions, limits, timer
                  |
        SQLite WAL durable store
          (group commit, FULL)
```

The protocol will include LOGIN, GET_PAPER, SAVE, HEARTBEAT, SUBMIT, and RESUME. Each SAVE carries a client sequence number and question identifier. Identical retries will return the stored result; conflicting reuse of a sequence will be rejected. A session token will allow RESUME after a disconnect. The server will own the exam deadline and include remaining time in acknowledgements.

The load generator will model uniform and burst arrivals, periodic saves, heartbeats, random disconnects, reconnect/resume, per-request connections, slow clients, and synchronized submissions. The Docker lab will use an internal-only network with campus, broadband, and mobile client containers. Delay and loss profiles will approximate different paths; the report will identify which network properties were not emulated.

## Test plan and success measures

Each configuration will use at least five random seeds where practical. We will report means and 95% confidence intervals, retain raw JSON and kernel evidence, and distinguish target-scale runs from smoke tests.

| Test area | Planned comparison | Main measures |
|---|---|---|
| Concurrency and arrival | Threaded versus asyncio; 100 to 2,000 clients; 10-second and 60-second arrivals | Login/SAVE latency, errors, throughput, CPU, memory, file descriptors |
| Deadline and durability | 2,000 submissions over five seconds; group-commit behavior; restart after acknowledged save | ACK window, duplicate/lost answers, recovery result |
| Connections and failures | Persistent versus per-request; 5% disconnect/reconnect; server restart | Connections, TIME_WAIT, reconnects, connect errors, recovered answers |
| Heterogeneous clients | Campus, broadband, and mobile profiles | Per-group latency, goodput, heartbeat behavior, Jain fairness |
| Transport tuning | Listen backlog, TCP_NODELAY, socket buffers, congestion control | Queue counters, p95/p99 latency, retransmissions, packet traces |
| Security checks | Bounded slow-client and SYN-cookie tests in the internal lab only | Listen drops, SYN cookies, legitimate-client errors, side effects |

Design goals are login p95 below two seconds for 2,000 arrivals in 60 seconds, SAVE p99 below one second, all deadline submissions acknowledged within ten seconds, zero lost acknowledged saves after restart, and a connection failure rate below 0.5% after retries. Results will be compared with these goals, not treated as universal limits for other hardware.

## Risks and safeguards

| Risk | Safeguard |
|---|---|
| NAT users are rejected by a per-IP cap | Release pre-auth IP accounting after login and rate-limit by session thereafter |
| Client disconnect loses an answer or creates a duplicate | Durable ACK-after-commit, sequence-numbered idempotent saves, and resume tests |
| Deadline burst overloads the writer | Repeated submission-spike test, bounded queues, and explicit overload behavior |
| Slow clients hold resources | Read timeout, connection cap, and bounded partial-frame probe |
| Security traffic leaves the lab | Verify Docker `Internal=true` before every security experiment; never target campus, production, or public hosts |
| Measurements are mistaken for production capacity | Record Docker/kernel settings and disclose missing resource or packet evidence |

## Proposed work split and schedule

This is a proposed allocation for the group to review; the individual contribution statement must record each member's actual work.

| Member | Proposed focus |
|---|---|
| Muhammad Salman Sharif | Protocol and session behavior, durable storage, correctness and recovery checks |
| Syed Fawad Abbas | Load-generator scenarios, isolated lab runs, transport evidence and result processing |
| Both members | Review both concurrency models, compare results, justify stakeholder trade-offs, prepare report and demo |

The work is organized in three stages: define requirements and protocol; implement both server models and the simulator; then run repeated experiments, analyze the capacity model, and prepare the report and demonstration. Each member should be able to explain the server, measurements, and limitations during the viva.

## References and tools

Background references include RFC 9293, *Transmission Control Protocol (TCP)*; RFC 6298, *Computing TCP's Retransmission Timer*; and RFC 4987, *TCP SYN Flooding Attacks and Common Mitigations*. The implementation uses Python, SQLite, and Docker. AI assistance from OpenAI Codex must be disclosed under course policy, and the group must review and understand all retained code and results.
