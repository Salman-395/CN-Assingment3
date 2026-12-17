# Online Exam TCP Server

Parts 1–8 implement the TCP protocol, thread-per-connection and asyncio servers, durable storage, simulator, metrics, local experiment matrix, and isolated Docker lab. The paper is a demo default; exam duration is configurable and persisted in the database.

## Run

From this directory, choose a server in terminal 1. Thread-per-connection:

```powershell
python server_threaded.py --host 127.0.0.1 --port 9000 --db exam.db --duration 3600
```

Or event-driven asyncio (keep a separate database when comparing):

```powershell
python server_async.py --host 127.0.0.1 --port 9000 --db exam-async.db --duration 3600
```

In terminal 2:

```powershell
python student_client.py --student S001
```

For a remote lab, bind to the server's lab interface and restrict access with the lab firewall. Do not expose this prototype to the public internet.

Run a simulator from another terminal:

```powershell
python loadgen.py --clients 20 --duration 10 --arrival uniform --arrival-seconds 5 --interval 2 --disconnect-rate 0.05 --seed 42
```

Use `--arrival burst` for simultaneous logins, `--submit-spread 5` for a five-second submission window, and `--slow-client-ms` to pause a client. The simulator prints counts and latency summaries as JSON. Treat it as a functional load tool rather than a controlled benchmark; save outputs and repeat configurations with different seeds. Run security stress experiments only in an isolated lab network.

For E4 connection reuse, add `--mode persistent` (one TCP connection per student) or `--mode per-request` (new connection for each protocol request). `experiment_matrix.py --scenario E4-reuse` runs both modes for the two servers and records connection counts and latency summaries. Run on loopback first; ephemeral-port and TIME_WAIT conclusions require Linux kernel snapshots from the lab.

Repeat a controlled local configuration (example smoke run):

```powershell
python run_experiment.py --model async --clients 100 --repetitions 5 --arrival uniform --arrival-seconds 10 --duration 10 --interval 2 --out experiments/runs
```

Set `--model threaded` to compare the thread-per-connection server. Each repetition gets a distinct seed, database, metrics CSV, and JSON summary. Five target-scale repetitions for both server models are saved under `labnet/evidence/`; additional experiment coverage and limitations are listed in the traceability document.

Run the local E1/E2/E3/E5 matrix (the full default includes 100–2,000 clients and five repetitions, so it can take time):

```powershell
python experiment_matrix.py --scenario all --repetitions 5 --out experiments/matrix
```

Use `--scenario E2-burst --repetitions 1 --scale 0.02` for a smoke run. The starter capacity model prints its inputs and estimates:

```powershell
python capacity_model.py --students 2000 --burst-seconds 60 --save-interval 30 --submit-window 5
```

The capacity output is analytical only. Measured evidence for connection churn, network paths, backlog settings and bounded slow clients is described in the assignment documents. Some kernel counter deltas, TCP buffer/congestion comparisons and packet-trace analysis remain outstanding.

## Isolated Docker lab

The topology in `labnet/` uses an internal Docker network with no external routing. It creates a server plus campus, broadband and mobile clients. Build and start it with `python labnet/lab.py up`, then verify isolation with `python labnet/lab.py check`. Apply a client path profile with `python labnet/lab.py profile campus` (or `broadband` / `mobile`), and capture socket, link and sockstat snapshots with `python labnet/lab.py capture`. Stop it with `python labnet/lab.py down`. The scripts refuse to run network probes unless Docker reports the network as internal.

`python labnet/run_heterogeneous.py` stores an E6 smoke run in `labnet/evidence/heterogeneous-smoke.json`. `python labnet/run_slow_probe.py` runs a bounded 20-client partial-frame probe only inside that internal network and stores before/during/after server socket counts. This probes slow-client resource use without SYN flooding or external targets. The TCP_NODELAY toggle is available to the local experiment runner through E8; its current smoke outputs are under `experiments/e8-smoke/`.

## Assignment documents

The current status and remaining experiments are tracked in `docs/REQUIREMENTS_TRACEABILITY.md`. Procedures are in `docs/TRANSPORT_EXPERIMENT_GUIDE.md`, with collected kernel evidence interpreted in `docs/TRANSPORT_RESULTS.md`. Calculations and results are in `docs/CAPACITY_ANALYSIS.md`, `docs/SERVER_MODEL_COMPARISON.md`, `docs/E2_10_SECOND_BURST.md`, `docs/E5_RECONNECT_TARGET.md`, `docs/E7_SYN_COOKIE_COMPARISON.md`, and `docs/E8_TUNING_SMOKE.md`. The report is in `docs/FINAL_REPORT.docx` with its editable Markdown source in `docs/FINAL_REPORT.md`. The ethics undertaking, tool disclosure, and group contribution record are in `docs/ETHICS_AND_CONTRIBUTIONS.md`; check the proposed individual allocations against the actual work before submission.

## Protocol

Each TCP message is a 4-byte unsigned network-order length followed by UTF-8 JSON (maximum 1 MiB). TCP reads may be partial; `protocol.py` reads the complete header and body. Replies contain `remaining_seconds` based on a deadline persisted in SQLite, so restarting the process does not restart the exam timer.

Messages: `LOGIN {student_id}`, `GET_PAPER {session_token}`, `SAVE {session_token,seq,question_id,answer}`, `HEARTBEAT {session_token}`, `SUBMIT {session_token,seq}`, and `RESUME {session_token}`. A session token is returned by LOGIN. SAVE uses a unique sequence per session and is idempotent: a retry with identical content returns an ACK, while reusing a sequence with different content is rejected. RESUME returns all durable saves. SQLite WAL with `synchronous=FULL` uses a 5 ms / 100-write group-commit batch; each SAVE and SUBMIT is acknowledged only after its batch transaction commits. This retains durable ACKs while amortizing flush cost. SUBMIT is also idempotent.

Connection read timeout: 30 seconds. Listen backlog: 256. Connection cap: configurable (default 2,500). A generous 2,500-connection pre-auth cap per source IP applies only until LOGIN or RESUME succeeds; authenticated students are limited by their own session buckets (20 requests/sec, burst 40), not by a shared NAT address. Logs are JSON lines with operation latency. On shutdown, each server writes a CSV snapshot (default `server_metrics.csv`) containing accepts, active connections, requests, errors and latency summary. No fabricated performance claims are included.

## Current scope and next parts

The implementation checks cover framing, duplicate-save behavior, database reopen, login/save/resume/submit on asyncio, login/save on the threaded server, simulator behavior, metrics CSV, and hard-kill/restart recovery. Target-scale repetitions and isolated-lab evidence are saved under `labnet/evidence/`. See `docs/REQUIREMENTS_TRACEABILITY.md` for the remaining checks and experiments before submission.

AI assistance used: OpenAI Codex assisted with initial implementation. Review and understand the code before submission, as required by the assignment.

