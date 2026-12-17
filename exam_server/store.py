"""SQLite WAL store. FULL synchronous commits make acknowledged writes durable."""
import json
import sqlite3
import threading
import time
import queue
from concurrent.futures import Future


class Store:
    def __init__(self, path="exam.db"):
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=30)
        self.lock = threading.RLock()
        with self.db:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, student TEXT NOT NULL, created REAL NOT NULL, submitted INTEGER NOT NULL DEFAULT 0)")
            self.db.execute("CREATE TABLE IF NOT EXISTS answers(token TEXT NOT NULL, seq INTEGER NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, saved REAL NOT NULL, PRIMARY KEY(token, seq), FOREIGN KEY(token) REFERENCES sessions(token))")
            self.db.execute("CREATE TABLE IF NOT EXISTS exam_meta(key TEXT PRIMARY KEY, value REAL NOT NULL)")
        self._writes=queue.Queue()
        self._writer=threading.Thread(target=self._writer_loop,name="sqlite-group-commit",daemon=True)
        self._writer.start()

    def _write(self, operation, values):
        future=Future()
        self._writes.put((operation,values,future))
        return future.result(timeout=60)

    def _writer_loop(self):
        while True:
            first=self._writes.get()
            if first is None: return
            batch=[first]
            deadline=time.monotonic()+.005
            while len(batch)<100:
                remaining=deadline-time.monotonic()
                if remaining<=0: break
                try:item=self._writes.get(timeout=remaining)
                except queue.Empty:break
                if item is None:
                    self._writes.put(None)
                    break
                batch.append(item)
            results=[]; errors=[]
            with self.lock:
                try:
                    for operation,values,future in batch:
                        if operation=="save":
                            token,seq,question,answer=values
                            encoded=json.dumps(answer,ensure_ascii=False)
                            row=self.db.execute("SELECT question,answer FROM answers WHERE token=? AND seq=?",(token,seq)).fetchone()
                            if row is not None and row!=(question,encoded):
                                errors.append((future,ValueError("sequence number was reused with different content")))
                                continue
                        results.append((operation,values,future))
                    if results:
                        with self.db:
                            for operation,values,future in results:
                                if operation=="session":
                                    self.db.execute("INSERT INTO sessions(token,student,created) VALUES(?,?,?)",values)
                                    value=None
                                elif operation=="save":
                                    token,seq,question,answer=values
                                    self.db.execute("INSERT OR IGNORE INTO answers(token,seq,question,answer,saved) VALUES(?,?,?,?,?)",(token,seq,question,json.dumps(answer,ensure_ascii=False),time.time()))
                                    value=self.db.execute("SELECT COUNT(*) FROM answers WHERE token=?",(token,)).fetchone()[0]
                                else:
                                    (token,)=values
                                    self.db.execute("UPDATE sessions SET submitted=1 WHERE token=?",(token,))
                                    value=self.db.execute("SELECT submitted FROM sessions WHERE token=?",(token,)).fetchone()[0]
                                future._group_result=value
                    for future,error in errors: future.set_exception(error)
                    for operation,values,future in results: future.set_result(future._group_result)
                except Exception as exc:
                    for _,_,future in batch:
                        if not future.done():future.set_exception(exc)

    def deadline(self, duration_seconds):
        """Persist the authoritative UTC deadline so process restart cannot reset the timer."""
        with self.lock, self.db:
            row=self.db.execute("SELECT value FROM exam_meta WHERE key='deadline' ").fetchone()
            if row is None:
                deadline=time.time()+duration_seconds
                self.db.execute("INSERT INTO exam_meta(key,value) VALUES('deadline',?)",(deadline,))
                return deadline
            return row[0]

    def create_session(self, token, student):
        self._write("session",(token,student,time.time()))

    def session(self, token):
        with self.lock:
            return self.db.execute("SELECT student,created,submitted FROM sessions WHERE token=?", (token,)).fetchone()

    def save(self, token, seq, question, answer):
        return self._write("save",(token,seq,question,answer))

    def answers(self, token):
        with self.lock:
            return self.db.execute("SELECT seq,question,answer FROM answers WHERE token=? ORDER BY seq", (token,)).fetchall()

    def submit(self, token):
        return self._write("submit",(token,))

    def close(self):
        self._writes.put(None)
        self._writer.join(timeout=5)
        with self.lock:
            self.db.close()
