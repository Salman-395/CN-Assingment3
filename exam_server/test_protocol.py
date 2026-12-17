"""Fast local checks for framing and durable, idempotent answer storage."""
import os
import tempfile
import unittest
import asyncio
import json
import random
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

from protocol import MAX_FRAME, encode, receive
from store import Store
from server_async import Service
from server_threaded import BoundedThreadingServer, Handler, State
from loadgen import run_student


class ProtocolRecoveryTests(unittest.TestCase):
    def test_length_prefixed_frame(self):
        import io
        class Stream:
            def __init__(self, data): self.data=io.BytesIO(data)
            def recv(self, size): return self.data.read(min(size,2))
        message={"type":"RESUME","session_token":"token"}
        self.assertEqual(receive(Stream(encode(message))),message)

    def test_frame_rejects_zero_and_oversize_lengths(self):
        import struct
        class Stream:
            def __init__(self,data): self.data=data
            def recv(self,size):
                part,self.data=self.data[:size],self.data[size:]
                return part
        for size in (0,MAX_FRAME+1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                receive(Stream(struct.pack("!I",size)))

    def test_save_retry_conflict_and_database_reopen(self):
        with tempfile.TemporaryDirectory(dir=os.getcwd()) as folder:
            path=os.path.join(folder,"recovery.db")
            first=Store(path)
            try:
                token="test-session"
                first.create_session(token,"test")
                self.assertEqual(first.save(token,7,"Q1","durable"),1)
                self.assertEqual(first.save(token,7,"Q1","durable"),1)
                with self.assertRaises(ValueError): first.save(token,7,"Q1","changed")
            finally:
                first.close()
            recovered=Store(path)
            try:
                self.assertEqual(recovered.answers(token),[(7,"Q1",'"durable"')])
            finally:
                recovered.close()

    def test_per_session_limit_does_not_block_shared_ip_students(self):
        from limits import Limits
        limits=Limits(preauth_per_ip=2,session_rate=0,session_burst=1)
        self.assertTrue(limits.connect_ip("192.0.2.1"))
        self.assertTrue(limits.connect_ip("192.0.2.1"))
        self.assertFalse(limits.connect_ip("192.0.2.1"))
        limits.authenticate_ip("192.0.2.1")
        self.assertTrue(limits.connect_ip("192.0.2.1"))
        self.assertTrue(limits.allow_request("student-a"))
        self.assertFalse(limits.allow_request("student-a"))
        self.assertTrue(limits.allow_request("student-b"))
        limits.disconnect_ip("192.0.2.1"); limits.disconnect_ip("192.0.2.1")
        self.assertTrue(limits.connect_ip("192.0.2.1"))

    def test_metrics_csv_contains_latency_and_counts(self):
        import csv
        from metrics import Metrics
        with tempfile.TemporaryDirectory(dir=os.getcwd()) as folder:
            metrics=Metrics(); metrics.connected(); metrics.request("SAVE",12.5); metrics.error(); metrics.disconnected()
            path=os.path.join(folder,"metrics.csv")
            snap=metrics.write_csv(path)
            with open(path,newline="",encoding="utf-8") as f: row=next(csv.DictReader(f))
            self.assertEqual(snap["requests"],1)
            self.assertEqual(row["errors"],"1")
            self.assertEqual(float(row["latency_p99_ms"]),12.5)
    def test_async_server_login_save_resume_submit(self):
        async def exercise():
            with tempfile.TemporaryDirectory(dir=os.getcwd()) as folder:
                store=Store(os.path.join(folder,"integration.db"))
                service=Service(store,600,10)
                server=await asyncio.start_server(service.handle,"127.0.0.1",0)
                port=server.sockets[0].getsockname()[1]
                async def call(reader,writer,msg):
                    writer.write(encode(msg)); await writer.drain()
                    size=int.from_bytes(await asyncio.wait_for(reader.readexactly(4),2),"big")
                    reply=json.loads(await asyncio.wait_for(reader.readexactly(size),2))
                    if reply.get("type")=="ERROR": self.fail(reply["message"])
                    return reply
                try:
                    reader,writer=await asyncio.open_connection("127.0.0.1",port)
                    token=(await call(reader,writer,{"type":"LOGIN","student_id":"test"}))["session_token"]
                    msg={"type":"SAVE","session_token":token,"seq":1,"question_id":"Q1","answer":"saved"}
                    self.assertEqual((await call(reader,writer,msg))["stored_saves"],1)
                    self.assertEqual((await call(reader,writer,msg))["stored_saves"],1)
                    writer.close(); await writer.wait_closed()
                    reader,writer=await asyncio.open_connection("127.0.0.1",port)
                    resumed=await call(reader,writer,{"type":"RESUME","session_token":token})
                    self.assertEqual(resumed["saves"],[{"seq":1,"question_id":"Q1","answer":"saved"}])
                    submit={"type":"SUBMIT","session_token":token,"seq":1}
                    self.assertTrue((await call(reader,writer,submit))["submitted"])
                    self.assertTrue((await call(reader,writer,submit))["submitted"])
                    self.assertEqual(store.session(token)[2],1)
                    writer.close(); await writer.wait_closed()
                finally:
                    server.close(); await server.wait_closed(); store.close()
        asyncio.run(exercise())

    def test_threaded_server_login_save_resume(self):
        with tempfile.TemporaryDirectory(dir=os.getcwd()) as folder:
            store=Store(os.path.join(folder,"threaded.db"))
            state=State(store,600,10); state.started=__import__("time").time()
            server=BoundedThreadingServer(("127.0.0.1",0),Handler,state)
            import threading, socket
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            try:
                sock=socket.create_connection(server.server_address,timeout=2)
                def call(msg): sock.sendall(encode(msg)); return receive(sock)
                token=call({"type":"LOGIN","student_id":"threaded"})["session_token"]
                msg={"type":"SAVE","session_token":token,"seq":2,"question_id":"Q1","answer":"ok"}
                self.assertEqual(call(msg)["stored_saves"],1)
                self.assertEqual(call(msg)["stored_saves"],1)
                sock.close()
            finally:
                server.shutdown(); server.server_close(); thread.join(2); store.close()

    def test_simulator_against_async_server(self):
        async def exercise():
            with tempfile.TemporaryDirectory(dir=os.getcwd()) as folder:
                store=Store(os.path.join(folder,"loadgen.db"))
                service=Service(store,600,10)
                server=await asyncio.start_server(service.handle,"127.0.0.1",0)
                port=server.sockets[0].getsockname()[1]
                try:
                    for mode in ("persistent","per-request"):
                        stats={"logins":0,"reconnects":0,"connections":0,"saves":0,"heartbeats":0,"submits":0,"errors":0,"login_ms":[],"save_ms":[],"submit_ms":[],"submit_ack_at":[],"error_types":__import__("collections").Counter()}
                        args=SimpleNamespace(host="127.0.0.1",port=port,timeout=2,duration=.15,interval=.05,heartbeat_interval=.05,disconnect_rate=0,reconnect_max=.1,submit_spread=0,slow_client_ms=0,mode=mode)
                        await asyncio.wait_for(run_student(args,f"sim-{mode}",asyncio.get_running_loop().time(),random.Random(3),stats),3)
                        self.assertEqual(stats["errors"],0,f"{mode} simulator errors: {stats['error_types']}")
                        self.assertEqual(stats["logins"],1)
                        self.assertGreaterEqual(stats["saves"],1)
                        self.assertEqual(stats["submits"],1)
                        if mode=="per-request": self.assertGreater(stats["connections"],stats["saves"])
                finally:
                    server.close(); await server.wait_closed(); store.close()
        asyncio.run(exercise())

    def test_hard_kill_and_server_restart_preserves_acknowledged_save(self):
        with tempfile.TemporaryDirectory(dir=os.getcwd()) as folder:
            db=os.path.join(folder,"crash.db")
            probe=socket.socket(); probe.bind(("127.0.0.1",0)); port=probe.getsockname()[1]; probe.close()
            def start():
                proc=subprocess.Popen([sys.executable,"server_async.py","--host","127.0.0.1","--port",str(port),"--db",db,"--duration","600"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                for _ in range(100):
                    if proc.poll() is not None: raise RuntimeError("server exited during startup")
                    try:
                        check=socket.create_connection(("127.0.0.1",port),timeout=.2); check.close(); return proc
                    except OSError: time.sleep(.05)
                proc.kill(); raise RuntimeError("server did not start")
            def request(sock,message): sock.sendall(encode(message)); return receive(sock)
            proc=start()
            try:
                sock=socket.create_connection(("127.0.0.1",port),timeout=2)
                token=request(sock,{"type":"LOGIN","student_id":"crash-test"})["session_token"]
                saved=request(sock,{"type":"SAVE","session_token":token,"seq":9,"question_id":"Q3","answer":"ACK survives hard kill"})
                self.assertEqual(saved["seq"],9)
                deadline_before=saved["remaining_seconds"]
                sock.close()
                proc.kill(); proc.wait(timeout=5)
                proc=start()
                sock=socket.create_connection(("127.0.0.1",port),timeout=2)
                resumed=request(sock,{"type":"RESUME","session_token":token})
                self.assertEqual(resumed["saves"],[{"seq":9,"question_id":"Q3","answer":"ACK survives hard kill"}])
                self.assertLessEqual(resumed["remaining_seconds"],deadline_before)
                sock.close()
            finally:
                if proc.poll() is None: proc.kill(); proc.wait(timeout=5)



if __name__=="__main__": unittest.main()
