"""Length-prefixed JSON messages for the exam TCP protocol."""
import json
import struct

MAX_FRAME = 1024 * 1024


def encode(message: dict) -> bytes:
    body = json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if not body or len(body) > MAX_FRAME:
        raise ValueError("message exceeds frame limit")
    return struct.pack("!I", len(body)) + body


def recv_exact(sock, size: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < size:
        part = sock.recv(size - len(chunks))
        if not part:
            raise EOFError("peer disconnected")
        chunks.extend(part)
    return bytes(chunks)


def receive(sock) -> dict:
    size = struct.unpack("!I", recv_exact(sock, 4))[0]
    if size == 0 or size > MAX_FRAME:
        raise ValueError("invalid frame length")
    value = json.loads(recv_exact(sock, size).decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("message must be a JSON object")
    return value
