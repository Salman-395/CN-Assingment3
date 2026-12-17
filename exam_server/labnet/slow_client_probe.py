"""Bounded slow-client behavior probe for use only inside exam-lab-isolated."""
import argparse
import socket
import time


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host",default="exam-lab-server",choices=("exam-lab-server",))
    p.add_argument("--port",type=int,default=9000)
    p.add_argument("--clients",type=int,default=20,choices=range(1,51))
    p.add_argument("--hold-seconds",type=float,default=2)
    a=p.parse_args()
    sockets=[]
    try:
        for _ in range(a.clients):
            s=socket.create_connection((a.host,a.port),timeout=3)
            s.sendall(b"\x00\x00") # intentionally incomplete four-byte frame header
            sockets.append(s)
        print(f"opened={len(sockets)} partial_frames={len(sockets)} hold_seconds={a.hold_seconds}")
        time.sleep(a.hold_seconds)
    finally:
        for s in sockets:s.close()
        print(f"closed={len(sockets)}")


if __name__=="__main__":main()
