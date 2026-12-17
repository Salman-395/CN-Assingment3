"""NAT-aware admission and per-session request rate limiting."""
import threading
import time


class TokenBucket:
    def __init__(self, rate_per_second, burst):
        self.rate=float(rate_per_second)
        self.capacity=float(burst)
        self.tokens=float(burst)
        self.updated=time.monotonic()

    def take(self):
        now=time.monotonic()
        self.tokens=min(self.capacity,self.tokens+(now-self.updated)*self.rate)
        self.updated=now
        if self.tokens >= 1:
            self.tokens-=1
            return True
        return False


class Limits:
    """Loose pre-auth IP cap, then independent per-session request buckets."""
    def __init__(self, preauth_per_ip=2500, session_rate=20, session_burst=40):
        self.preauth_per_ip=preauth_per_ip
        self.session_rate=session_rate
        self.session_burst=session_burst
        self._sessions={}
        self._ip_connections={}
        self._lock=threading.Lock()

    def allow_login(self, ip, active_from_ip):
        # This cap only applies before authentication and is intentionally NAT-tolerant.
        return active_from_ip < self.preauth_per_ip

    def connect_ip(self, ip):
        with self._lock:
            current=self._ip_connections.get(ip,0)
            if current >= self.preauth_per_ip:
                return False
            self._ip_connections[ip]=current+1
            return True

    def disconnect_ip(self, ip):
        with self._lock:
            current=self._ip_connections.get(ip,0)-1
            if current>0: self._ip_connections[ip]=current
            else: self._ip_connections.pop(ip,None)

    def authenticate_ip(self, ip):
        """Remove a connection from the pre-auth IP count after LOGIN/RESUME."""
        self.disconnect_ip(ip)

    def allow_request(self, token):
        with self._lock:
            bucket=self._sessions.get(token)
            if bucket is None:
                bucket=TokenBucket(self.session_rate,self.session_burst)
                self._sessions[token]=bucket
            return bucket.take()

    def forget(self, token):
        with self._lock:
            self._sessions.pop(token,None)
