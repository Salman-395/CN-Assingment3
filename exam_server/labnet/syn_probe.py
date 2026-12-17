"""Send a bounded SYN-only sample to the isolated exam lab server."""
import argparse
import ipaddress
import socket
import struct
import time


def checksum(data):
    if len(data) & 1:
        data += b"\0"
    total = sum(struct.unpack("!%dH" % (len(data)//2), data))
    while total >> 16:
        total = (total & 0xffff) + (total >> 16)
    return (~total) & 0xffff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True)
    parser.add_argument("--source", required=True, help="unused address inside the isolated Docker subnet")
    parser.add_argument("--count", type=int, default=1024)
    parser.add_argument("--rate", type=float, default=1000, help="maximum packets per second")
    args = parser.parse_args()
    if not 1 <= args.count <= 2048 or args.rate <= 0:
        parser.error("count must be 1..2048 and rate must be positive")
    ipaddress.ip_address(args.target)
    ipaddress.ip_address(args.source)
    sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_RAW)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_HDRINCL, 1)
    start = time.monotonic()
    for i in range(args.count):
        sport = 20000 + i
        seq = (0x514e0000 + i) & 0xffffffff
        tcp = struct.pack("!HHLLBBHHH", sport, 9000, seq, 0, 5 << 4, 0x02, 64240, 0, 0)
        pseudo = socket.inet_aton(args.source) + socket.inet_aton(args.target) + struct.pack("!BBH", 0, socket.IPPROTO_TCP, len(tcp))
        tcp = tcp[:16] + struct.pack("!H", checksum(pseudo + tcp)) + tcp[18:]
        ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 40, i & 0xffff, 0x4000, 64, socket.IPPROTO_TCP, 0, socket.inet_aton(args.source), socket.inet_aton(args.target))
        ip = ip[:10] + struct.pack("!H", checksum(ip)) + ip[12:]
        sock.sendto(ip + tcp, (args.target, 9000))
        target_time = start + (i + 1) / args.rate
        time.sleep(max(0, target_time - time.monotonic()))
    sock.close()
    print({"target": args.target, "source": args.source, "syn_packets": args.count, "rate_limit_pps": args.rate, "elapsed_seconds": round(time.monotonic()-start, 3)})


if __name__ == "__main__":
    main()
