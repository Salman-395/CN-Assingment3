"""V3 asyncio event-driven server; shares the durable protocol/store with V1."""
import argparse
import asyncio
import json
import logging
import secrets
import socket
import time
from protocol import MAX_FRAME, encode
from store import Store
from limits import Limits
from metrics import Metrics

PAPER = {"title":"Sample Mid-term", "duration_seconds":3600, "questions":[{"id":"Q1","text":"Sample question 1"},{"id":"Q2","text":"Sample question 2"}]}


async def receive(reader):
    header = await reader.readexactly(4)
    size = int.from_bytes(header, "big")
    if not 0 < size <= MAX_FRAME:
        raise ValueError("invalid frame length")
    value = json.loads((await reader.readexactly(size)).decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("message must be a JSON object")
    return value


class Service:
    def __init__(self, store, duration, max_clients,nodelay=False,socket_buffer=0):
        self.store, self.duration, self.max_clients = store, duration, max_clients
        self.deadline = store.deadline(duration)
        self.limits = Limits()
        self.metrics = Metrics()
        self.nodelay=nodelay
        self.socket_buffer=socket_buffer
        self.active = 0
        self.lock = asyncio.Lock()
        self.counters = {"accepts":0,"requests":0,"errors":0}

    async def handle(self, reader, writer):
        if self.nodelay:
            sock=writer.get_extra_info("socket")
            if sock is not None: sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        if self.socket_buffer:
            sock=writer.get_extra_info("socket")
            if sock is not None:
                sock.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,self.socket_buffer)
                sock.setsockopt(socket.SOL_SOCKET,socket.SO_SNDBUF,self.socket_buffer)
        peer=writer.get_extra_info("peername")
        ip=peer[0] if peer else "unknown"
        admitted=self.limits.connect_ip(ip)
        ip_counted=admitted
        if not admitted:
            self.counters["errors"] += 1
            writer.close()
            await writer.wait_closed()
            return
        async with self.lock:
            if self.active >= self.max_clients:
                self.counters["errors"] += 1
                self.limits.disconnect_ip(ip)
                writer.close()
                await writer.wait_closed()
                return
            self.active += 1
            self.counters["accepts"] += 1
        self.metrics.connected()
        token = None
        try:
            while True:
                try:
                    msg = await asyncio.wait_for(receive(reader), timeout=30)
                except asyncio.TimeoutError:
                    break
                then = time.perf_counter()
                op = msg.get("type")
                if token and op not in ("LOGIN","RESUME") and not self.limits.allow_request(token):
                    raise ValueError("session request rate exceeded; retry shortly")
                if op == "LOGIN":
                    student = str(msg.get("student_id", "")).strip()
                    if not student: raise ValueError("student_id required")
                    token = secrets.token_urlsafe(32)
                    await asyncio.to_thread(self.store.create_session,token,student)
                    self.limits.authenticate_ip(ip); ip_counted=False
                    result = {"type":"ACK","op":op,"session_token":token}
                elif op == "RESUME":
                    token = str(msg.get("session_token", ""))
                    if not self.store.session(token): raise ValueError("unknown session")
                    if ip_counted:
                        self.limits.authenticate_ip(ip); ip_counted=False
                    result = {"type":"ACK","op":op,"saves":[{"seq":r[0],"question_id":r[1],"answer":json.loads(r[2])} for r in self.store.answers(token)]}
                elif op in ("GET_PAPER","SAVE","HEARTBEAT","SUBMIT"):
                    token = str(msg.get("session_token") or token or "")
                    session = self.store.session(token) if token else None
                    if not session: raise ValueError("LOGIN or RESUME required")
                    if op == "GET_PAPER": result = {"type":"ACK","op":op,"paper":PAPER}
                    elif op == "HEARTBEAT": result = {"type":"ACK","op":op}
                    elif op == "SUBMIT":
                        await asyncio.to_thread(self.store.submit,token)
                        result = {"type":"ACK","op":op,"seq":msg.get("seq"),"submitted":True}
                    else:
                        seq, question = msg.get("seq"), msg.get("question_id")
                        if not isinstance(seq,int) or seq < 0 or not question or "answer" not in msg: raise ValueError("SAVE requires nonnegative seq, question_id and answer")
                        count = await asyncio.to_thread(self.store.save,token,seq,str(question),msg["answer"])
                        result = {"type":"ACK","op":op,"seq":seq,"stored_saves":count}
                else: raise ValueError("unsupported message type")
                result["remaining_seconds"] = max(0,int(self.deadline-time.time()))
                writer.write(encode(result))
                await writer.drain()
                self.counters["requests"] += 1
                self.metrics.request(op,(time.perf_counter()-then)*1000)
                logging.info(json.dumps({"event":"request","op":op,"latency_ms":round((time.perf_counter()-then)*1000,3),"remaining_seconds":result["remaining_seconds"]}))
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        except Exception as exc:
            self.counters["errors"] += 1
            self.metrics.error()
            try:
                writer.write(encode({"type":"ERROR","message":str(exc)}))
                await writer.drain()
            except (ConnectionError, OSError): pass
        finally:
            self.active -= 1
            if ip_counted: self.limits.disconnect_ip(ip)
            self.metrics.disconnected()
            writer.close()
            try: await writer.wait_closed()
            except OSError: pass


async def run(args):
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(message)s")
    service = Service(Store(args.db),args.duration,args.max_clients,args.nodelay,args.socket_buffer)
    server = await asyncio.start_server(service.handle,args.host,args.port,backlog=args.backlog,limit=MAX_FRAME+4)
    logging.info("async server listening on %s:%d max_clients=%d backlog=%d",args.host,args.port,args.max_clients,args.backlog)
    async with server:
        try: await server.serve_forever()
        except asyncio.CancelledError: pass
        finally:
            logging.info("shutdown counters=%s",service.counters)
            service.metrics.write_csv(args.metrics)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--host",default="127.0.0.1"); p.add_argument("--port",type=int,default=9000)
    p.add_argument("--db",default="exam.db"); p.add_argument("--duration",type=int,default=3600)
    p.add_argument("--max-clients",type=int,default=2500); p.add_argument("--backlog",type=int,default=256)
    p.add_argument("--metrics",default="server_metrics.csv")
    p.add_argument("--nodelay",action="store_true")
    p.add_argument("--socket-buffer",type=int,default=0,help="set SO_RCVBUF and SO_SNDBUF on accepted sockets (0 keeps OS defaults)")
    asyncio.run(run(p.parse_args()))


if __name__=="__main__": main()
