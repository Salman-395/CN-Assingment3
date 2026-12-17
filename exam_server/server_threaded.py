"""V1 thread-per-connection TCP exam server."""
import argparse
import json
import logging
import secrets
import socket
import socketserver
import threading
import time
from protocol import encode, receive
from store import Store
from limits import Limits
from metrics import Metrics

PAPER = {"title": "Sample Mid-term", "duration_seconds": 3600, "questions": [{"id": "Q1", "text": "Sample question 1"}, {"id": "Q2", "text": "Sample question 2"}]}


class State:
    def __init__(self, db, duration, max_clients, nodelay=False):
        self.db, self.duration, self.max_clients = db, duration, max_clients
        self.deadline = db.deadline(duration)
        self.limits = Limits()
        self.metrics = Metrics()
        self.nodelay=nodelay
        self.connected = 0
        self.lock = threading.Lock()
        self.counters = {"accepts": 0, "requests": 0, "errors": 0}

    def reply(self, sock, msg):
        msg.setdefault("remaining_seconds", max(0, int(self.deadline - time.time())))
        sock.sendall(encode(msg))


class Handler(socketserver.BaseRequestHandler):
    def setup(self):
        self.request.settimeout(30)
        if self.server.state.nodelay:
            self.request.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        self.ip=self.client_address[0]
        self.admitted=self.server.state.limits.connect_ip(self.ip)
        self.ip_counted=self.admitted
        if not self.admitted: self.request.close(); return
        with self.server.state.lock:
            self.server.state.connected += 1
            self.server.state.counters["accepts"] += 1
        self.server.state.metrics.connected()

    def finish(self):
        if self.admitted:
            if self.ip_counted: self.server.state.limits.disconnect_ip(self.ip)
            with self.server.state.lock:
                self.server.state.connected -= 1
            self.server.state.metrics.disconnected()

    def handle(self):
        state, token = self.server.state, None
        if not self.admitted: return
        while True:
            try:
                msg = receive(self.request)
                started = time.perf_counter()
                kind = msg.get("type")
                if token and kind not in ("LOGIN","RESUME") and not state.limits.allow_request(token):
                    raise ValueError("session request rate exceeded; retry shortly")
                if kind == "LOGIN":
                    student = str(msg.get("student_id", "")).strip()
                    if not student:
                        raise ValueError("student_id required")
                    token = secrets.token_urlsafe(32)
                    state.db.create_session(token, student)
                    state.limits.authenticate_ip(self.ip); self.ip_counted=False
                    result = {"type": "ACK", "op": kind, "session_token": token}
                elif kind == "RESUME":
                    token = str(msg.get("session_token", ""))
                    if not state.db.session(token):
                        raise ValueError("unknown session")
                    if self.ip_counted:
                        state.limits.authenticate_ip(self.ip); self.ip_counted=False
                    result = {"type": "ACK", "op": kind, "saves": [{"seq": r[0], "question_id": r[1], "answer": json.loads(r[2])} for r in state.db.answers(token)]}
                elif kind in ("GET_PAPER", "SAVE", "SUBMIT", "HEARTBEAT"):
                    token = str(msg.get("session_token") or token or "")
                    row = state.db.session(token) if token else None
                    if not row:
                        raise ValueError("LOGIN or RESUME required")
                    if kind == "GET_PAPER":
                        result = {"type": "ACK", "op": kind, "paper": PAPER}
                    elif kind == "SAVE":
                        seq, question = msg.get("seq"), msg.get("question_id")
                        if not isinstance(seq, int) or seq < 0 or not question or "answer" not in msg:
                            raise ValueError("SAVE requires nonnegative seq, question_id and answer")
                        count = state.db.save(token, seq, str(question), msg["answer"])
                        result = {"type": "ACK", "op": kind, "seq": seq, "stored_saves": count}
                    elif kind == "SUBMIT":
                        state.db.submit(token)
                        result = {"type": "ACK", "op": kind, "seq": msg.get("seq"), "submitted": True}
                    else:
                        result = {"type": "ACK", "op": kind}
                else:
                    raise ValueError("unsupported message type")
                state.counters["requests"] += 1
                result["remaining_seconds"] = max(0, int(state.deadline - time.time()))
                self.request.sendall(encode(result))
                state.metrics.request(kind,(time.perf_counter()-started)*1000)
                logging.info(json.dumps({"event":"request", "op":kind, "latency_ms":round((time.perf_counter()-started)*1000,3), "remaining_seconds":result["remaining_seconds"]}))
            except (EOFError, ConnectionError, socket.timeout):
                return
            except Exception as exc:
                state.counters["errors"] += 1
                state.metrics.error()
                try:
                    self.request.sendall(encode({"type":"ERROR", "message":str(exc)}))
                except OSError:
                    return


class BoundedThreadingServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 256

    def __init__(self, address, handler, state):
        self.state = state
        self.reserved = 0
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        with self.state.lock:
            if self.reserved >= self.state.max_clients:
                request.close()
                self.state.counters["errors"] += 1
                return
            self.reserved += 1
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self.state.lock:
                self.reserved -= 1

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--db", default="exam.db")
    parser.add_argument("--duration", type=int, default=3600)
    parser.add_argument("--max-clients", type=int, default=2500)
    parser.add_argument("--metrics", default="server_metrics.csv")
    parser.add_argument("--nodelay", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    state = State(Store(args.db), args.duration, args.max_clients,args.nodelay)
    state.started = time.time()
    with BoundedThreadingServer((args.host, args.port), Handler, state) as server:
        logging.info("listening on %s:%d; max clients=%d", args.host, args.port, args.max_clients)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            logging.info("shutdown counters=%s", state.counters)
        finally:
            state.metrics.write_csv(args.metrics)


if __name__ == "__main__":
    main()
