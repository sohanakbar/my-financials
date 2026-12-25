"""My Financials: starts a private server on this laptop and opens it in its own window."""
import argparse, base64, binascii, hmac, http.client, json, os, secrets, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from aesgcm import BadKey  # noqa: E402
from vault import Bad, Vault  # noqa: E402
import phone  # noqa: E402

PORTS = range(47821, 47831)
WEB = {"/": ("index.html", "text/html; charset=utf-8"), "/app.css": ("app.css", "text/css; charset=utf-8"),
       "/app.js": ("app.js", "text/javascript; charset=utf-8"), "/fnavy.png": ("fnavy.png", "image/png"),
       **{f"/fonts/{f}.woff2": (f"fonts/{f}.woff2", "font/woff2") for f in ("poppins-600", "inter", "hind-latin", "hind-bengali")}}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")



def mine():
    """The owner's own shops, areas and old account names, kept out of the code. Without the file the app works the same, only with general words."""
    try:
        with open(os.path.join(os.path.dirname(HERE), "private.json"), encoding="utf-8") as h:
            d = json.load(h)
        return json.dumps({k: d[k] for k in ("shops", "areas", "oldAccounts") if k in d}).encode()
    except (OSError, ValueError, TypeError):
        return b"{}"


class App:
    def __init__(self, folder):
        self.v = Vault(folder)
        self.token, self.fails, self.wait_until = None, 0, 0
        self.active, self.missed, self.guard = time.monotonic(), 0, threading.Lock()

    def minutes(self):
        r = self.v.data["c"]["settings"].get("lock", {}) if self.v.open else {}
        return min(120, max(1, r.get("v", 10)))

    def lock(self):
        self.token = None
        self.v.close()

    def opened(self):
        self.token, self.active = secrets.token_urlsafe(32), time.monotonic()
        return {"token": self.token, "data": self.v.live()}

    def attempt(self, fn):
        """Password checks run one at a time and slow down after wrong tries."""
        with self.guard:
            left = self.wait_until - time.monotonic()
            if left > 0:
                raise Bad(f"Too many wrong tries. Wait {int(left) + 1} seconds.")
            try:
                r = fn()
            except BadKey:
                self.fails += 1
                if self.fails >= 5:
                    self.wait_until = time.monotonic() + min(300, 15 * 2 ** (self.fails - 5))
                raise
            self.fails = 0
            return r


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version, protocol_version = "MyFinancials", "", "HTTP/1.1"
    app = None

    def log_message(self, *a):
        pass

    def reply(self, code, body, kind="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                     ("Content-Security-Policy", CSP), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                     ("Referrer-Policy", "no-referrer"), ("Cross-Origin-Resource-Policy", "same-origin"),
                     ("Cross-Origin-Opener-Policy", "same-origin")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Only this app's own page may talk to the server, not other websites."""
        me = f"127.0.0.1:{self.server.server_port}"
        ok = self.headers.get("Host") == me and self.headers.get("Origin") in (None, "http://" + me)
        if not ok:
            self.close_connection = True
            self.reply(403, {"error": "Not allowed."})
        return ok

    def authed(self):
        t = self.app.token
        ok = bool(t) and self.app.v.open and hmac.compare_digest(self.headers.get("X-Token", "").encode(), t.encode())
        if not ok:
            self.reply(401, {"error": "Locked."})
        return ok

    def do_GET(self):
        if not self.local():
            return
        self.app.missed = 0
        if self.path in WEB:
            f, kind = WEB[self.path]
            try:
                with open(os.path.join(HERE, "web", f), "rb") as h:
                    return self.reply(200, h.read().replace(b"const MINE={};", b"const MINE=" + mine() + b";") if f == "app.js" else h.read(), kind)
            except FileNotFoundError:
                pass
        elif self.path == "/api/status":
            v = self.app.v
            return self.reply(200, {"app": "My Financials", "ver": 6, "state": "open" if v.open else "locked" if v.exists else "new"})
        elif self.path == "/api/backup":
            if self.authed():
                self.reply(200, self.app.v._read().encode(), "application/octet-stream")
            return
        self.reply(404, {"error": "Not found."})

    def do_POST(self):
        a, p = self.app, self.path
        try:
            size = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            size = -1
        if not 0 <= size <= (60_000_000 if p == "/api/restore" else 4_000_000):
            self.close_connection = True
            return self.reply(413, {"error": "Too large."})
        raw = self.rfile.read(size)
        if not self.local():
            return
        a.missed = 0
        if self.headers.get("Content-Type") != "application/json":
            return self.reply(415, {"error": "Not allowed."})
        try:
            b = json.loads(raw or b"{}")
            if not isinstance(b, dict):
                raise ValueError
            s = lambda k: b[k] if isinstance(b.get(k), str) else ""
            if p == "/api/setup":
                with a.guard:
                    code = a.v.create(s("password"))
                return self.reply(200, {**a.opened(), "recovery": code})
            if p == "/api/unlock":
                a.attempt(lambda: a.v.unlock(s("password")))
                return self.reply(200, a.opened())
            if p == "/api/recover":
                a.attempt(lambda: a.v.recover(s("code"), s("password")))
                return self.reply(200, a.opened())
            if p == "/api/restore":
                a.attempt(lambda: a.v.restore(s("file"), s("password")))
                return self.reply(200, a.opened())
            if not self.authed():
                return
            if p == "/api/ping":
                if b.get("active"):
                    a.active = time.monotonic()
                return self.reply(200, {"ok": 1})
            a.active = time.monotonic()
            if p == "/api/ops":
                return self.reply(200, {"done": a.v.apply(b.get("ops"))})
            if p == "/api/phone":
                known = a.v.data.get("phone", "")
                if b.get("ask"):
                    return self.reply(200, {"paired": bool(known)})
                code = phone.clean(s("code")) or known
                if len(code) != 16:
                    raise Bad("Type the 16 letters and numbers shown on the phone.")
                got = phone.read(base64.b64decode(s("file"), validate=True) if b.get("file") else phone.from_usb(a.v.dir), code)
                if code != known:
                    a.v.pair(code)
                a.v.before_phone()
                a.active = time.monotonic()
                return self.reply(200, {"got": got, "gone": a.v.gone()})
            if p == "/api/safe":
                a.v.before_phone("before-update")
                return self.reply(200, {"ok": 1})
            if p == "/api/password":
                a.attempt(lambda: a.v.verify(s("old")))
                a.v.set_password(s("password"))
                return self.reply(200, {"ok": 1})
            if p == "/api/newcode":
                a.attempt(lambda: a.v.verify(s("password")))
                return self.reply(200, {"recovery": a.v.new_code()})
            if p == "/api/lock":
                a.lock()
                return self.reply(200, {"ok": 1})
            self.reply(404, {"error": "Not found."})
        except BadKey:
            self.reply(403, {"error": "That code isn't right." if p == "/api/recover" else "That password isn't right."})
        except Bad as e:
            self.reply(400, {"error": str(e)})
        except (ValueError, RecursionError, EOFError, binascii.Error):
            self.reply(400, {"error": "That request isn't valid."})
        except OSError:
            self.reply(500, {"error": "Couldn't save to the disk. Check that the drive is connected and has space."})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def ours(port):
    """Is the program on this port a copy of My Financials that is already open?"""
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", "/api/status")
        return json.loads(c.getresponse().read()).get("app") == "My Financials"
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        return False


def window(port, folder):
    url = f"http://127.0.0.1:{port}/"
    for env, sub in (("ProgramFiles(x86)", r"Microsoft\Edge\Application\msedge.exe"), ("ProgramFiles", r"Microsoft\Edge\Application\msedge.exe"),
                     ("ProgramFiles", r"Google\Chrome\Application\chrome.exe")):
        exe = os.path.join(os.environ.get(env, ""), sub)
        if os.path.exists(exe):
            # its own profile: no extensions, no history shared with everyday browsing
            subprocess.Popen([exe, "--app=" + url, "--user-data-dir=" + os.path.join(folder, "window"), "--window-size=1440,960",
                              "--install-autogenerated-theme=0,35,69",  # navy top bar; otherwise Windows paints it in its own accent colour
                              "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync"])
            return
    webbrowser.open(url)


def watch(app, server, stay):
    while True:
        time.sleep(20)
        if app.v.open and time.monotonic() - app.active > app.minutes() * 60 + 30:
            app.lock()
        app.missed += 1
        if app.missed > 9 and not stay:  # window has been closed for about 3 minutes
            app.lock()
            server.shutdown()
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(os.path.dirname(HERE), "data"))
    ap.add_argument("--port", type=int)
    ap.add_argument("--no-window", action="store_true")
    o = ap.parse_args()
    server = None
    for p in ([o.port] if o.port else PORTS):
        try:
            server = Server(("127.0.0.1", p), Handler)
            break
        except OSError:
            if ours(p):
                return o.no_window or window(p, o.data)
    if not server:
        raise SystemExit("No free port for My Financials.")
    Handler.app = App(o.data)
    threading.Thread(target=watch, args=(Handler.app, server, o.no_window), daemon=True).start()
    if not o.no_window:
        window(server.server_port, o.data)
    server.serve_forever()


if __name__ == "__main__":
    main()
