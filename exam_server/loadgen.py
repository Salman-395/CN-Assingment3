"""Configurable asyncio student simulator. Run only against your own lab server."""
import argparse
import asyncio
import json
import random
import statistics
import time
from collections import Counter
from protocol import MAX_FRAME, encode


async def receive(reader):
    size=int.from_bytes(await reader.readexactly(4),"big")
    if not 0<size<=MAX_FRAME: raise ValueError("invalid frame")
    value=json.loads((await reader.readexactly(size)).decode())
    if value.get("type")=="ERROR": raise RuntimeError(value.get("message"))
    return value


async def call(reader,writer,message):
    writer.write(encode(message)); await writer.drain(); return await receive(reader)


async def run_student(args, student_id, launch_at, rng, stats, submit_at=None):
    await asyncio.sleep(max(0,launch_at-time.monotonic()))
    token=None; seq=0; end=None; reader=writer=None
    async def request(message):
        nonlocal reader,writer
        if writer is None or args.mode=="per-request":
            reader,writer=await asyncio.wait_for(asyncio.open_connection(args.host,args.port),args.timeout)
            stats["connections"]+=1
        try:
            reply=await call(reader,writer,message)
            if args.mode=="per-request":
                writer.close(); await writer.wait_closed(); reader=writer=None
            return reply
        except Exception:
            if writer is not None:
                writer.close()
                try: await writer.wait_closed()
                except OSError: pass
            reader=writer=None
            if token and message.get("type") not in ("LOGIN","RESUME"):
                await asyncio.sleep(rng.uniform(.05,.25))
                reader,writer=await asyncio.wait_for(asyncio.open_connection(args.host,args.port),args.timeout)
                stats["connections"]+=1; stats["reconnects"]+=1
                await call(reader,writer,{"type":"RESUME","session_token":token})
                return await request(message)
            raise
    try:
        login_started=time.perf_counter()
        ack=await request({"type":"LOGIN","student_id":student_id}); token=ack["session_token"]
        stats["login_ms"].append((time.perf_counter()-login_started)*1000)
        await request({"type":"GET_PAPER","session_token":token})
        stats["logins"]+=1
        end=max(time.monotonic()+args.duration,submit_at or 0)
        if args.slow_client_ms: await asyncio.sleep(args.slow_client_ms/1000)
        next_save=time.monotonic()
        next_heartbeat=next_save
        while time.monotonic()<end:
            if rng.random()<args.disconnect_rate and args.disconnect_rate:
                if writer is not None:
                    writer.close(); await writer.wait_closed(); reader=writer=None
                await asyncio.sleep(rng.uniform(0.1,args.reconnect_max))
                await request({"type":"RESUME","session_token":token}); stats["reconnects"]+=1
            now=time.monotonic()
            if now>=next_save:
                started=time.perf_counter()
                message={"type":"SAVE","session_token":token,"seq":seq,"question_id":"Q1","answer":f"{student_id}-{seq}"}
                await request(message)
                stats["save_ms"].append((time.perf_counter()-started)*1000); stats["saves"]+=1; seq+=1
                next_save=now+args.interval
            if now>=next_heartbeat:
                await request({"type":"HEARTBEAT","session_token":token}); stats["heartbeats"]+=1
                next_heartbeat=now+args.heartbeat_interval
            await asyncio.sleep(min(max(.01,next_save-time.monotonic()),max(.01,next_heartbeat-time.monotonic()),max(.01,end-time.monotonic())))
        if args.submit_spread:
            await asyncio.sleep(rng.uniform(0,args.submit_spread))
        started=time.perf_counter()
        await request({"type":"SUBMIT","session_token":token,"seq":seq})
        stats["submit_ms"].append((time.perf_counter()-started)*1000); stats["submits"]+=1
        stats["submit_ack_at"].append(time.time())
    except Exception as exc:
        stats["errors"]+=1; stats["error_types"][type(exc).__name__]+=1
    finally:
        if writer is not None:
            writer.close()
            try: await writer.wait_closed()
            except OSError: pass


def summary(values):
    if not values:return {"count":0}
    ordered=sorted(values)
    def pct(p): return round(ordered[min(len(ordered)-1,int((len(ordered)-1)*p))],2)
    return {"count":len(values),"mean_ms":round(statistics.mean(values),2),"p95_ms":pct(.95),"p99_ms":pct(.99)}


async def main_async(args):
    rng=random.Random(args.seed); stats={"logins":0,"reconnects":0,"connections":0,"saves":0,"heartbeats":0,"submits":0,"errors":0,"login_ms":[],"save_ms":[],"submit_ms":[],"submit_ack_at":[],"error_types":Counter()}
    origin=time.monotonic()+1
    if args.arrival=="burst": launches=[origin]*args.clients
    else: launches=[origin+rng.random()*args.arrival_seconds for _ in range(args.clients)]
    submit_at=origin+args.hold_until if args.hold_until is not None else None
    await asyncio.gather(*(run_student(args,f"sim-{i:06d}",launches[i],random.Random(args.seed+i),stats,submit_at) for i in range(args.clients)))
    submit_times=stats["submit_ack_at"]
    print(json.dumps({"config":vars(args),"results":{k:v for k,v in stats.items() if k not in ("login_ms","save_ms","submit_ms","submit_ack_at","error_types")},"errors_by_type":stats["error_types"],"login_latency":summary(stats["login_ms"]),"save_latency":summary(stats["save_ms"]),"submit_latency":summary(stats["submit_ms"]),"submit_ack_window_seconds":round(max(submit_times)-min(submit_times),3) if submit_times else 0,"submit_ack_first_epoch":min(submit_times) if submit_times else None,"submit_ack_last_epoch":max(submit_times) if submit_times else None,"seed":args.seed},indent=2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host",default="127.0.0.1"); p.add_argument("--port",type=int,default=9000)
    p.add_argument("--clients",type=int,default=100); p.add_argument("--duration",type=float,default=10)
    p.add_argument("--interval",type=float,default=3); p.add_argument("--arrival",choices=["burst","uniform"],default="uniform")
    p.add_argument("--heartbeat-interval",type=float,default=10)
    p.add_argument("--arrival-seconds",type=float,default=10); p.add_argument("--disconnect-rate",type=float,default=0)
    p.add_argument("--reconnect-max",type=float,default=2); p.add_argument("--submit-spread",type=float,default=0)
    p.add_argument("--mode",choices=("persistent","per-request"),default="persistent")
    p.add_argument("--hold-until",type=float,help="common seconds after experiment start to begin the submit spike")
    p.add_argument("--slow-client-ms",type=int,default=0); p.add_argument("--timeout",type=float,default=10); p.add_argument("--seed",type=int,default=1)
    args=p.parse_args()
    if args.clients<1 or args.duration<0 or args.interval<=0 or args.heartbeat_interval<=0 or not 0<=args.disconnect_rate<=1 or (args.hold_until is not None and args.hold_until<0): p.error("invalid numeric parameter")
    asyncio.run(main_async(args))


if __name__=="__main__":main()
