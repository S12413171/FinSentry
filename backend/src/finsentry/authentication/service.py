"""Bounded local prototype authentication using scrypt and opaque sessions."""
import hashlib, hmac, secrets, time, threading
from finsentry.config import get_settings

def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + digest.hex()

def verify_password(password: str, encoded: str) -> bool:
    try:
        salt_hex, expected = encoded.split(":", 1)
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError): return False

# Same scrypt work is performed for unknown users, avoiding an obvious username
# timing oracle. This hash is process-local and contains no usable credential.
_DUMMY_PASSWORD_HASH=hash_password("finsentry-non-login-dummy-verifier")

class Sessions:
    def __init__(self, ttl=1800): self.ttl=ttl; self.values={}; self.lock=threading.Lock(); self.failures={}
    def _purge(self, now):
        for key,item in list(self.values.items()):
            if item[2] <= now: self.values.pop(key,None)
    def issue(self, user_id, role):
        token=secrets.token_urlsafe(32); key=hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            now=time.monotonic(); self._purge(now)
            while len(self.values)>=10000: self.values.pop(next(iter(self.values)))
            self.values[key]=(user_id, role, now+self.ttl)
        return token
    def resolve(self, token):
        if not token: return None
        key=hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            self._purge(time.monotonic())
            item=self.values.get(key)
            if not item: return None
            return item[:2]
    def revoke(self, token):
        if token:
            with self.lock: self.values.pop(hashlib.sha256(token.encode()).hexdigest(),None)

    def record_failure(self,key,now):
        with self.lock:
            if key not in self.failures and len(self.failures)>=1024: self.failures.pop(next(iter(self.failures)))
            recent=[t for t in self.failures.get(key,[]) if now-t<60]
            self.failures[key]=(recent+[now])[-8:]
            return len(recent)+1

sessions=Sessions(ttl=get_settings().session_ttl_seconds)
