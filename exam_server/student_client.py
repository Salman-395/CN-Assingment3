"""Interactive student client with retry-safe SAVE sequence numbers."""
import argparse
import socket
from protocol import encode, receive


class Client:
    def __init__(self, host, port):
        self.sock = socket.create_connection((host, port), timeout=10)
        self.sock.settimeout(30)

    def call(self, message):
        self.sock.sendall(encode(message))
        response = receive(self.sock)
        if response.get("type") == "ERROR":
            raise RuntimeError(response["message"])
        return response


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=9000)
    p.add_argument("--student", default="student-001")
    p.add_argument("--resume", help="existing session token")
    a = p.parse_args()
    c = Client(a.host, a.port)
    if a.resume:
        login = c.call({"type":"RESUME", "session_token":a.resume})
        token, saves = a.resume, login.get("saves", [])
        print(f"Resumed; server has {len(saves)} saved answers")
    else:
        login = c.call({"type":"LOGIN", "student_id":a.student})
        token, saves = login["session_token"], []
        print("Session token (save it to resume):", token)
    paper = c.call({"type":"GET_PAPER", "session_token":token})["paper"]
    print(paper["title"], "—", len(paper["questions"]), "questions")
    # Resume from the highest sequence the server has durably stored.
    seq = max((item["seq"] for item in saves), default=-1) + 1
    print("Commands: save <question-id> <answer>, heartbeat, submit, quit")
    while True:
        try:
            parts = input("> ").strip().split(maxsplit=2)
            if not parts: continue
            command = parts[0].lower()
            if command == "save" and len(parts) == 3:
                seq += 1
                ack = c.call({"type":"SAVE", "session_token":token, "seq":seq, "question_id":parts[1], "answer":parts[2]})
            elif command == "heartbeat": ack = c.call({"type":"HEARTBEAT", "session_token":token})
            elif command == "submit":
                ack = c.call({"type":"SUBMIT", "session_token":token, "seq":seq})
            elif command == "quit": break
            else:
                print("Invalid command"); continue
            print("ACK", ack)
        except (OSError, RuntimeError, EOFError) as exc:
            print("Request failed; reconnect and resume with token:", exc)
            break
    c.sock.close()


if __name__ == "__main__":
    main()
