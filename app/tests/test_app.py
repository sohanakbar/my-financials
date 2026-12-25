"""Run: python app/tests/test_app.py"""
import glob, http.client, json, os, pathlib, sys, tempfile, threading, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import aesgcm, main, vault

PW = "correct horse 1"
TX = {"id": "t1", "t": "out", "date": "2026-12-24", "n": "Zebra-lunch", "a": 220.5, "k": "eat", "ac": "cash", "at": 1}


class Crypto(unittest.TestCase):
    def test_nist_vector(self):  # GCM spec, test case 16
        h = bytes.fromhex
        k = h("feffe9928665731c6d6a8f9467308308feffe9928665731c6d6a8f9467308308")
        pt = h("d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a721c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b39")
        aad, iv = h("feedfacedeadbeeffeedfacedeadbeefabaddad2"), h("cafebabefacedbaddecaf888")
        out = aesgcm.seal(k, pt, aad, iv)
        self.assertEqual(out[12:28].hex(), "76fc6ece0f4e1768cddf8853bb2d551b")
        self.assertEqual(out[28:].hex(), "522dc1f099567d07f47f37a32a84427d643a8cdcbfe5c0c97598a2bd2555d1aa8cb08e48590dbb3da7b08b1056828838c5f61e6393ba7a0abcc9f662")
        self.assertEqual(aesgcm.unseal(k, out, aad), pt)
        for i in (0, 15, 40):
            bad = bytearray(out); bad[i] ^= 1
            self.assertRaises(aesgcm.BadKey, aesgcm.unseal, k, bytes(bad), aad)


class Vaults(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.v = vault.Vault(self.t.name); self.code = self.v.create(PW)

    def tearDown(self):
        self.t.cleanup()

    def test_round_trip_and_nothing_readable(self):
        self.v.apply([{"c": "tx", "put": TX}])
        for f in glob.glob(self.t.name + "/**/*", recursive=True):
            if os.path.isfile(f):
                raw = pathlib.Path(f).read_bytes()
                for x in (b"Zebra", b"Groceries", PW.encode(), self.code.encode()):
                    self.assertNotIn(x, raw)
        w = vault.Vault(self.t.name)
        self.assertRaises(aesgcm.BadKey, w.unlock, PW + "x"); self.assertFalse(w.open)
        w.unlock(PW); self.assertEqual(w.live()["tx"][0]["a"], 220.5)

    def test_products_on_a_payment(self):
        it = [{"n": "Rice", "a": 100.5, "k": "groc"}, {"n": "\u099a\u09be\u09b2", "a": 120, "k": ""}]
        self.v.apply([{"c": "tx", "put": {**TX, "it": it, "w": "a note"}}]); t = self.v.live()["tx"][0]
        self.assertEqual((t["it"], t["w"]), (it, "a note"))
        w = vault.Vault(self.t.name); w.unlock(PW); self.assertEqual(w.live()["tx"][0]["it"], it)
        for bad in ("x", [1], [{"n": "a", "a": "b", "k": ""}], [{"n": "a", "a": 1, "k": ""}] * 121):
            with self.assertRaises(vault.Bad):
                self.v.apply([{"c": "tx", "put": {**TX, "it": bad}}])
        self.assertEqual(self.v.live()["tx"][0]["it"], it)

    def test_recovery_password_change_and_restore(self):
        self.v.apply([{"c": "tx", "put": TX}]); copy = self.v._read()
        self.v.recover(self.code.lower().replace("-", " "), "another pass 2")
        self.assertRaises(aesgcm.BadKey, self.v.unlock, PW); self.v.unlock("another pass 2")
        self.v.apply([{"c": "tx", "del": "t1"}]); self.assertEqual(self.v.live()["tx"], [])
        self.assertTrue(self.v.data["c"]["tx"]["t1"]["del"])
        self.assertRaises(aesgcm.BadKey, self.v.restore, copy, "wrong pass 3")
        self.assertEqual(self.v.live()["tx"], [])
        self.v.restore(copy, PW); self.assertEqual(len(self.v.live()["tx"]), 1)
        self.assertTrue(glob.glob(self.t.name + "/backups/before-restore*"))
        old = self.code; self.v.new_code()
        self.assertRaises(aesgcm.BadKey, self.v.recover, old, "whatever 123")

    def test_new_groups_old_groups_and_a_copy_before_the_update(self):
        for g in ("food", "house", "ride", "pers", "fam", "life"):
            self.v.apply([{"c": "cats", "put": {"id": "x" + g, "n": g, "g": g, "i": "cig"}}])
        with self.assertRaises(vault.Bad):
            self.v.apply([{"c": "cats", "put": {"id": "y", "n": "y", "g": "nope", "i": "cig"}}])
        self.v.before_phone("before-update")
        self.v.before_phone()
        names = os.listdir(self.v.bak)
        self.assertEqual([sum(x.startswith(k) for x in names) for k in ("before-update-", "before-phone-")], [1, 1])

    def test_bad_changes_leave_everything_alone(self):
        for bad in ({**TX, "a": -5}, {**TX, "a": float("nan")}, {**TX, "a": "5"}, {**TX, "date": "2026-02-30"}, {**TX, "t": "x"}, {**TX, "n": "x" * 99}, {"id": "q"}):
            self.assertRaises(vault.Bad, self.v.apply, [{"c": "tx", "put": TX}, {"c": "tx", "put": bad}])
        self.assertRaises(vault.Bad, self.v.apply, [{"c": "nope", "put": TX}])
        self.assertEqual(self.v.live()["tx"], [])
        self.assertRaises(vault.Bad, self.v.restore, "{}", PW)


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory(); cls.s = main.Server(("127.0.0.1", 0), main.Handler)
        main.Handler.app = cls.a = main.App(cls.t.name); threading.Thread(target=cls.s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.s.shutdown(); cls.s.server_close(); cls.t.cleanup()

    def call(self, m, p, body=None, **h):
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_port); d = {"Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in h.items()}}
        c.request(m, p, json.dumps(body) if body is not None else None, d); r = c.getresponse(); x = r.read(); c.close()
        return r.status, (json.loads(x) if "json" in r.getheader("Content-Type") else x), r

    def test_all(self):
        self.assertEqual(self.s.server_address[0], "127.0.0.1")
        self.assertEqual(self.call("POST", "/api/setup", {"password": "short"})[0], 400)
        st, d, _ = self.call("POST", "/api/setup", {"password": PW}); self.assertEqual(st, 200); tok = d["token"]
        self.assertEqual(self.call("POST", "/api/setup", {"password": PW})[0], 400)
        ops = {"ops": [{"c": "tx", "put": TX}]}
        self.assertEqual(self.call("POST", "/api/ops", ops)[0], 401)
        self.assertEqual(self.call("POST", "/api/ops", ops, X_Token="x")[0], 401)
        self.assertEqual(self.call("GET", "/api/backup")[0], 401)
        self.assertEqual(self.call("POST", "/api/ops", ops, X_Token=tok, Origin="https://evil.example")[0], 403)
        self.assertEqual(self.call("GET", "/api/status", None, Host="evil.example")[0], 403)
        self.assertEqual(self.call("POST", "/api/ops", ops, X_Token=tok)[0], 200)
        for p in ("/../vault.py", "/main.py", "/..%2fmain.py", "/data/my-financials.vault"):
            self.assertEqual(self.call("GET", p)[0], 404)
        self.assertIn("default-src 'none'", self.call("GET", "/api/status")[2].getheader("Content-Security-Policy"))
        self.assertEqual(self.call("POST", "/api/lock", {}, X_Token=tok)[0], 200)
        self.assertEqual(self.call("POST", "/api/ops", ops, X_Token=tok)[0], 401)
        for _ in range(5):
            self.assertEqual(self.call("POST", "/api/unlock", {"password": "wrong one"})[0], 403)
        st, d, _ = self.call("POST", "/api/unlock", {"password": PW}); self.assertEqual(st, 400); self.assertIn("Too many", d["error"])
        self.a.wait_until = 0
        st, d, _ = self.call("POST", "/api/unlock", {"password": PW}); self.assertEqual((st, len(d["data"]["tx"])), (200, 1))


class Phone(unittest.TestCase):
    def test_every_way_the_phone_can_be_missing_has_its_own_message(self):
        import re, phone
        codes = set(re.findall(r"'([A-Z]{4,})'", phone.SCRIPT)) - {"OK"}
        self.assertEqual(codes, set(phone.WHY))
        self.assertEqual(len(set(phone.WHY.values())), len(phone.WHY))

    def test_file_from_the_phone_code(self):
        """The Java class packed in the phone app writes it; this program reads it."""
        import glob, subprocess
        import phone
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        jb, tmp = glob.glob(os.path.join(root, "android-tools", "jdk", "*", "bin"))[0], os.path.join(root, "work", "tmp", "pack")
        os.makedirs(tmp, exist_ok=True)
        with open(os.path.join(tmp, "Go.java"), "w") as f:
            f.write('package bd.myfinancials; public class Go { public static void main(String[] a) throws Exception { java.nio.file.Files.write(java.nio.file.Paths.get(a[0]), Pack.seal(a[1].replace((char) 39, (char) 34), a[2])); } }')
        env = {**os.environ, "TEMP": tmp, "TMP": tmp}
        subprocess.run([os.path.join(jb, "javac"), "-d", tmp, os.path.join(root, "phone", "java", "bd", "myfinancials", "Pack.java"), os.path.join(tmp, "Go.java")], check=True, env=env)
        out, code = os.path.join(tmp, "x.mfp"), "ABCDEFGHJKMNPQRS"
        subprocess.run([os.path.join(jb, "java"), "-cp", tmp, "bd.myfinancials.Go", out, "{'v':1,'list':[]}", code], check=True, env=env)
        blob = open(out, "rb").read()
        self.assertEqual(phone.read(blob, "abcd-efgh-jkmn-pqrs"), {"v": 1, "list": []})
        for bad in (blob[:-1] + bytes([blob[-1] ^ 1]), blob[:40] + bytes([blob[40] ^ 1]) + blob[41:], b"junk" * 30):
            self.assertRaises(phone.Bad, phone.read, bad, code)
        self.assertRaises(phone.Bad, phone.read, blob, "ABCDEFGHJKMNPQRT")


class Watch(unittest.TestCase):
    """The idle lock and the shutdown after closing the window, with a sped-up clock."""
    def run_watch(self, stay, steps):
        with tempfile.TemporaryDirectory() as t:
            app, now, log = main.App(t), [0.0], []
            app.v.create(PW)

            class Clock:
                monotonic = staticmethod(lambda: now[0])

                @staticmethod
                def sleep(n):
                    now[0] += n
                    log.append((now[0], app.v.open))
                    if len(log) > steps:
                        raise SystemExit

            class Srv:
                down = False

                def shutdown(self):
                    self.down = True
            srv, real = Srv(), main.time
            main.time, app.active = Clock, 0
            try:
                main.watch(app, srv, stay)
            except SystemExit:
                pass
            finally:
                main.time = real
            return app, srv, now[0], log

    def test_shuts_down_after_window_closes(self):
        app, srv, t, _ = self.run_watch(False, 100)
        self.assertTrue(srv.down); self.assertFalse(app.v.open); self.assertLessEqual(t, 240)

    def test_locks_when_idle(self):
        app, srv, t, log = self.run_watch(True, 40)
        self.assertFalse(app.v.open); self.assertFalse(srv.down)
        shut = next(x for x, is_open in log if not is_open)
        self.assertTrue(600 <= shut <= 680, shut)


unittest.main()
