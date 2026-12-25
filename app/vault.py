"""One encrypted file holds everything. A random key locks the data; the password and the recovery
code each lock a copy of that key. Nothing readable is ever written to disk."""
import base64, datetime as dt, hashlib, json, math, os, re, secrets, threading, time, unicodedata

from aesgcm import BadKey, seal, unseal

AAD = b"MyFinancials-vault-1"
KDF = {"n": 2 ** 17, "r": 8, "p": 1}
ALPHA = "ABCDEFGHJKMNPQRSTVWXYZ23456789"
KEEP = 30

b64 = lambda b: base64.b64encode(b).decode()
unb = lambda s: base64.b64decode(s, validate=True)


class Bad(Exception):
    """A message that is safe to show."""


def _text(n):
    def f(v):
        if not isinstance(v, str) or len(v) > n:
            raise Bad("That text is too long.")
        return "".join(c for c in v if unicodedata.category(c)[0] != "C").strip()
    return f


def _num(lo, hi):
    def f(v):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
            raise Bad("That number is out of range.")
        v = round(v, 2)
        return int(v) if v == int(v) else v
    return f


def _date(v):
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", v):
            raise ValueError
        dt.date.fromisoformat(v)
    except (TypeError, ValueError):
        raise Bad("That date isn't valid.")
    return v


def _one(*a):
    def f(v):
        if v not in a:
            raise Bad("That choice isn't valid.")
        return v
    return f


def _items(v):
    """The products on a receipt: what, how much, which category."""
    if not isinstance(v, list) or len(v) > 120 or not all(isinstance(x, dict) for x in v):
        raise Bad("That list of products isn't valid.")
    return [{"n": _text(80)(x.get("n", "")), "a": _amt(x.get("a")), "k": _id(x.get("k", ""))} for x in v]


_flag, _id, _amt, _when = _one(0, 1), _text(100), _num(0.01, 1e10), _num(0, 1e14)
SCHEMA = {
    "tx": {"t": _one("out", "in", "move", "loan", "save"), "date": _date, "n": _text(80), "a": _amt, "k": _id, "ac": _id,
           "to": _id, "p": _text(60), "dir": _one("gave", "got"), "goal": _id, "back": _flag, "late": _flag,
           "rec": _id, "rm": _text(7), "src": _text(20), "bm": _text(7), "fx": _num(0, 1e8), "at": _when, "w": _text(200), "it": _items},
    "cats": {"n": _text(30), "g": _one("food", "house", "ride", "pers", "fam", "ess", "life", "com"), "i": _text(12), "lim": _num(0, 1e10), "fix": _flag, "ord": _num(0, 1e6)},
    "accounts": {"n": _text(30), "i": _one("bank", "phone", "cash"), "ord": _num(0, 1e6)},
    "checks": {"date": _date, "ac": _id, "a": _num(-1e10, 1e10), "at": _when},
    "goals": {"n": _text(40), "want": _amt, "base": _num(0, 1e10), "pm": _num(0, 1e10), "ord": _num(0, 1e14)},
    "recs": {"t": _one("out", "in"), "n": _text(60), "a": _num(0, 1e10), "last": _flag, "est": _flag, "day": _num(1, 31), "k": _id, "ac": _id, "start": _date,
             "fx": _num(0, 1e8), "off": _flag, "skip": _text(7), "sub": _flag},
    "rules": {"k": _id},
    "settings": {"v": _num(0, 1e10)},
}
NEED = {"tx": ("t", "date", "a", "at"), "cats": ("n", "g", "i"), "accounts": ("n", "i"), "checks": ("date", "ac", "a", "at"),
        "goals": ("n", "want"), "recs": ("t", "n", "a", "day", "start"), "rules": ("k",), "settings": ("v",)}
CATS = [("home", "Home", "ess", 1), ("groc", "Groceries", "ess", 0), ("trans", "Transport", "ess", 0), ("eat", "Eating out", "life", 0),
        ("shop", "Shopping", "life", 0), ("fam", "Family", "com", 1), ("subs", "Bills, fees", "com", 1)]
ACCTS = [("bank", "Bank", "bank"), ("wallet", "Wallet", "phone"), ("cash", "Cash", "cash")]


def fresh():
    now = int(time.time() * 1000)
    c = {k: {} for k in SCHEMA}
    for i, (k, n, g, f) in enumerate(CATS):
        c["cats"][k] = {"id": k, "n": n, "g": g, "i": k, "lim": 0, "fix": f, "ord": i, "upd": now}
    for i, (k, n, ic) in enumerate(ACCTS):
        c["accounts"][k] = {"id": k, "n": n, "i": ic, "ord": i, "upd": now}
    return {"v": 1, "c": c}


def _kek(secret, salt, p):
    if not (2 ** 14 <= p["n"] <= 2 ** 20 and p["n"] & (p["n"] - 1) == 0 and 1 <= p["r"] <= 16 and 1 <= p["p"] <= 4):
        raise Bad("This file isn't a My Financials backup.")
    s = unicodedata.normalize("NFC", secret).encode()
    return hashlib.scrypt(s, salt=salt, n=p["n"], r=p["r"], p=p["p"], dklen=32, maxmem=256 * p["n"] * p["r"])


def _wrap(secret, dek):
    salt = os.urandom(16)
    return {"salt": b64(salt), **KDF, "key": b64(seal(_kek(secret, salt, KDF), dek, AAD + b"-key"))}


def _unwrap(secret, d):
    return unseal(_kek(secret, unb(d["salt"]), d), unb(d["key"]), AAD + b"-key")


def _code(s):
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def check_password(p):
    if not isinstance(p, str) or not 8 <= len(p) <= 200:
        raise Bad("Use at least 8 characters.")


class Vault:
    def __init__(self, folder):
        self.dir, self.path = folder, os.path.join(folder, "my-financials.vault")
        self.bak = os.path.join(folder, "backups")
        os.makedirs(self.bak, exist_ok=True)
        self.lock = threading.RLock()
        self.dek = self.data = self.head = None

    exists = property(lambda s: os.path.exists(s.path))
    open = property(lambda s: s.dek is not None)

    # ---- files
    def _write(self, path, text):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        for i in range(10):  # antivirus can hold the file for a moment
            try:
                return os.replace(tmp, path)
            except PermissionError:
                if i == 9:
                    raise
                time.sleep(0.05 * (i + 1))

    def _read(self):
        with open(self.path, encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def _parse(text):
        try:
            f = json.loads(text)
            if f["app"] != "My Financials" or f["v"] != 1:
                raise ValueError
            [f[a][b] for a in ("pw", "rc") for b in ("salt", "n", "r", "p", "key")], f["body"]
            return f
        except (ValueError, KeyError, TypeError):
            raise Bad("This file isn't a My Financials backup, or it is damaged.")

    def _pack(self, data):
        body = seal(self.dek, json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), AAD)
        return json.dumps({**self.head, "body": b64(body)})

    def _save(self, data=None):
        data = data or self.data
        text = self._pack(data)
        day = os.path.join(self.bak, dt.date.today().isoformat() + ".vault")
        if self.exists and not os.path.exists(day):
            self._write(day, self._read())
            old = sorted(x for x in os.listdir(self.bak) if re.fullmatch(r"\d{4}-\d\d-\d\d\.vault", x))
            for x in old[:-KEEP]:
                os.remove(os.path.join(self.bak, x))
        self._write(self.path, text)
        self.data = data

    # ---- locking
    def create(self, password):
        with self.lock:
            if self.exists:
                raise Bad("My Financials is already set up.")
            check_password(password)
            self.dek, code = os.urandom(32), self._newcode()
            self.head = {"app": "My Financials", "v": 1, "pw": _wrap(password, self.dek), "rc": _wrap(_code(code), self.dek)}
            self._save(fresh())
            return code

    @staticmethod
    def _newcode():
        return "-".join("".join(secrets.choice(ALPHA) for _ in range(5)) for _ in range(5))

    def _load(self, text, which, secret):
        f = self._parse(text)
        dek = _unwrap(secret, f[which])
        data = json.loads(unseal(dek, unb(f["body"]), AAD))
        for k in SCHEMA:
            data["c"].setdefault(k, {})
        self.dek, self.data, self.head = dek, data, {k: f[k] for k in ("app", "v", "pw", "rc")}

    def unlock(self, password):
        with self.lock:
            self._load(self._read(), "pw", password)

    def recover(self, code, password):
        check_password(password)
        with self.lock:
            self._load(self._read(), "rc", _code(code))
            self.head["pw"] = _wrap(password, self.dek)
            self._save()

    def restore(self, text, password):
        with self.lock:
            before = self._read() if self.exists else None
            self._load(text, "pw", password)
            if before:
                self._write(os.path.join(self.bak, time.strftime("before-restore-%Y%m%d-%H%M%S.vault")), before)
            self._save()

    def verify(self, password):
        with self.lock:
            _unwrap(password, self.head["pw"])

    def set_password(self, password):
        check_password(password)
        with self.lock:
            self.head = {**self.head, "pw": _wrap(password, self.dek)}
            self._save()

    def new_code(self):
        with self.lock:
            code = self._newcode()
            self.head = {**self.head, "rc": _wrap(_code(code), self.dek)}
            self._save()
            return code

    def close(self):
        with self.lock:
            self.dek = self.data = self.head = None

    # ---- changes: every record keeps when it changed, and deletions leave a marker, so a phone can sync later
    def apply(self, ops):
        if not isinstance(ops, list) or not 0 < len(ops) <= 5000:
            raise Bad("Nothing to save.")
        with self.lock:
            c = {k: dict(v) for k, v in self.data["c"].items()}
            done = []
            for op in ops:
                if not isinstance(op, dict) or op.get("c") not in SCHEMA:
                    raise Bad("That change isn't valid.")
                name, rec = op["c"], op.get("put")
                sch = SCHEMA[name]
                if rec is None:
                    rid, rec = _id(op.get("del")), {}
                    out = {"id": rid, "del": 1, **({"by": "phone"} if op.get("by") == "phone" else {})}
                else:
                    if not isinstance(rec, dict):
                        raise Bad("That change isn't valid.")
                    rid = _id(rec.get("id"))
                    out = {"id": rid, **{k: sch[k](v) for k, v in rec.items() if k in sch}}
                    if any(k not in out or out[k] == "" for k in NEED[name]):
                        raise Bad("Something is missing. Fill in every field.")
                if not rid:
                    raise Bad("That change isn't valid.")
                out["upd"] = max(int(time.time() * 1000), c[name].get(rid, {}).get("upd", 0) + 1)
                c[name][rid] = out
                done.append({"c": name, "rec": out})
            self._save({**self.data, "c": c})
            return done

    def pair(self, code):
        with self.lock:
            self._save({**self.data, "phone": code})

    def before_phone(self, name="before-phone"):
        """A copy to go back to, taken before the phone's history is added or the data is updated."""
        with self.lock:
            self._write(os.path.join(self.bak, name + time.strftime("-%Y%m%d-%H%M%S.vault")), self._read())
            for x in sorted(x for x in os.listdir(self.bak) if x.startswith(name + "-"))[:-5]:
                os.remove(os.path.join(self.bak, x))

    def gone(self):
        """Phone entries deleted here by hand, which must not come back."""
        with self.lock:
            return [k for k, r in self.data["c"]["tx"].items() if k.startswith("p-") and r.get("del") and r.get("by") != "phone"]

    def live(self):
        with self.lock:
            return {k: [r for r in v.values() if not r.get("del")] for k, v in self.data["c"].items()}
