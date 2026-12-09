"""What you change in the dashboard (deal stages, blocked people and domains, quick reply texts) lives in one GitHub
Actions variable, HQ_STATE, encrypted with DASHBOARD_PASSWORD the same way as the dashboard data. The public repo and
its run logs only ever show the encrypted text.

Shape once decrypted:
  {"deals": {"<lead id>": {"stage": "interested", "price": 150, "note": "", "at": "...", "paid_at": "..."}},
   "blocked": {"emails": ["a@b.com"], "domains": ["spam.com"]},
   "templates": [{"name": "...", "text": "..."}], "currency": "$"}
A lead id is the first 10 characters of the SHA-1 of the lowercased email address.
"""
import base64
import gzip
import hashlib
import json
import os

ITER = 210_000
STAGES = ("replied", "interested", "quoted", "paid", "lost")


def lid(email):
    return hashlib.sha1((email or "").strip().lower().encode()).hexdigest()[:10]


def _key(password, salt, iterations):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations).derive(password.encode())


def encrypt(obj, password, compress=False):
    """{"v", "iter", "salt", "iv", "data"} (+ "z": 1 when the JSON was gzipped first). The browser reverses it."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, iv = os.urandom(16), os.urandom(12)
    raw = json.dumps(obj, separators=(",", ":")).encode()
    if compress:
        raw = gzip.compress(raw, 9)
    b = lambda x: base64.b64encode(x).decode()
    box = {"v": 1, "iter": ITER, "salt": b(salt), "iv": b(iv), "data": b(AESGCM(_key(password, salt, ITER)).encrypt(iv, raw, None))}
    if compress:
        box["z"] = 1
    return box


def decrypt(box, password):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    d = lambda x: base64.b64decode(x)
    raw = AESGCM(_key(password, d(box["salt"]), int(box["iter"]))).decrypt(d(box["iv"]), d(box["data"]), None)
    if box.get("z"):
        raw = gzip.decompress(raw)
    return json.loads(raw)


def load():
    """The dashboard state, or an empty one when it is not set or cannot be read. Never raises."""
    empty = {"deals": {}, "blocked": {"emails": [], "domains": []}, "templates": [], "currency": "$"}
    raw, pw = os.getenv("HQ_STATE", "").strip(), os.getenv("DASHBOARD_PASSWORD", "")
    if not raw or not pw:
        return empty
    try:
        st = decrypt(json.loads(raw), pw)
    except Exception as e:
        print(f"HQ_STATE could not be read ({type(e).__name__}); dashboard blocks are not applied this run")
        return empty
    for k, v in empty.items():
        st.setdefault(k, v)
    st["blocked"].setdefault("emails", [])
    st["blocked"].setdefault("domains", [])
    return st


def blocked_sets(st):
    emails = {e.strip().lower() for e in st.get("blocked", {}).get("emails", []) if e and e.strip()}
    domains = {d.strip().lower().lstrip("@") for d in st.get("blocked", {}).get("domains", []) if d and d.strip()}
    return emails, domains


def is_blocked(email, emails, domains):
    e = (email or "").strip().lower()
    return e in emails or e.split("@")[-1] in domains
