"""Thread-safe server counters and CSV snapshots for experiment analysis."""
import csv
import os
import threading
import time


class Metrics:
    def __init__(self):
        self._lock=threading.Lock()
        self.started=time.time()
        self.accepts=0
        self.active=0
        self.requests=0
        self.errors=0
        self.latencies=[]
        self.by_operation={}

    def connected(self):
        with self._lock:
            self.accepts+=1; self.active+=1

    def disconnected(self):
        with self._lock:
            self.active=max(0,self.active-1)

    def request(self, operation, latency_ms):
        with self._lock:
            self.requests+=1
            self.latencies.append(float(latency_ms))
            self.by_operation[operation]=self.by_operation.get(operation,0)+1

    def error(self):
        with self._lock: self.errors+=1

    def snapshot(self):
        with self._lock:
            values=sorted(self.latencies)
            def percentile(p):
                return values[min(len(values)-1,int((len(values)-1)*p))] if values else 0.0
            return {"timestamp":time.time(),"uptime_seconds":time.time()-self.started,
                    "accepts":self.accepts,"active_connections":self.active,
                    "requests":self.requests,"errors":self.errors,
                    "latency_mean_ms":sum(values)/len(values) if values else 0.0,
                    "latency_p95_ms":percentile(.95),"latency_p99_ms":percentile(.99)}

    def write_csv(self,path):
        os.makedirs(os.path.dirname(os.path.abspath(path)),exist_ok=True)
        row=self.snapshot()
        with open(path,"w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=list(row))
            writer.writeheader(); writer.writerow(row)
        return row
