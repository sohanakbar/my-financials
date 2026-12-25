"""Builds the phone app. Usage: python build.py [--demo | --page | --trial]   Everything it writes stays inside this project."""
import base64, glob, io, json, os, re, secrets, shutil, struct, subprocess, sys, zipfile
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); T = os.path.join(ROOT, "android-tools"); O = os.path.join(H, "out"); TMP = os.path.join(ROOT, "work", "tmp")
rd = lambda *p: open(os.path.join(*p), encoding="utf-8").read()
DEMO = "--demo" in sys.argv
def private():
    """The owner's account endings, shops and areas. They stay in private.json and never go online; the demo uses the example file."""
    p = os.path.join(ROOT, "private.example.json" if DEMO else "private.json")
    if not os.path.exists(p): sys.exit("private.json is missing. Copy private.example.json to it and fill in the last three digits of each EBL account.")
    d = json.loads(rd(p))
    if not all(re.fullmatch(r"\d{3}", k) and v in ("sav", "loan") for k, v in d["ends"].items()): sys.exit("The account endings in private.json aren't valid.")
    return d
def fill(s, name, v):
    if s.count(f"const {name}={{}};") + s.count(f"const {name} = {{}};") != 1: sys.exit(f"The place for {name} wasn't found.")
    return re.sub(rf"const {name} ?= ?\{{\}};", lambda m: f"const {name} = {json.dumps(v)};", s)
def page(extra=""):
    lap = rd(os.environ.get("MF_APP") or os.path.join(ROOT, "app"), "web", "app.js"); icons = lap[lap.index("const P={"):lap.index("const ICONS=")]; me = private(); icons = fill(icons, "MINE", {k: v for k, v in me.items() if k in ("shops", "areas")}); rings = re.search(r"const RINGS=.*", lap)[0]
    f = lambda n: "data:font/woff2;base64," + base64.b64encode(open(os.path.join(ROOT, "app", "web", "fonts", n), "rb").read()).decode()
    css = "".join(f'@font-face{{font-family:{a};src:url({f(b)}) format("woff2");font-weight:{w}{u}}}' for a, b, w, u in (("Inter", "inter.woff2", "400 700", ""), ('"Hind Siliguri"', "hind-bengali.woff2", "400 700", "")))
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\';script-src \'unsafe-inline\';style-src \'unsafe-inline\';font-src data:;img-src data:"><title>My Financials</title><style>'
            + css + rd(H, "web", "app.css") + "</style></head><body><main></main><nav></nav><script>" + extra + icons + rings + "\n" + fill(rd(H, "web", "read.js"), "ENDS", me["ends"]) + "\n" + rd(H, "web", "receipt.js") + "\n" + rd(H, "web", "app.js") + "</script></body></html>")
def run(*a, **k): subprocess.run([str(x) for x in a], check=True, env=ENV, **k)
os.makedirs(TMP, exist_ok=True); os.makedirs(O, exist_ok=True)
ENV = {**os.environ, "TEMP": TMP, "TMP": TMP, "JAVA_TOOL_OPTIONS": f'"-Djava.io.tmpdir={TMP}"', "ANDROID_USER_HOME": os.path.join(ROOT, "work", "android-home")}
if DEMO:
    os.makedirs(os.path.join(H, "test", "page"), exist_ok=True); open(os.path.join(H, "test", "page", "demo.html"), "w", encoding="utf-8").write(page(rd(H, "test", "demo.js"))); sys.exit()
if "--page" in sys.argv:
    os.makedirs(os.path.join(H, "test", "page"), exist_ok=True); open(os.path.join(H, "test", "page", "index.html"), "w", encoding="utf-8").write(page(rd(H, "test", "fake-phone.js"))); sys.exit()
B = glob.glob(os.path.join(T, "build-tools", "*"))[0]; J = glob.glob(os.path.join(T, "jdk", "*", "bin"))[0]; A = os.path.join(T, "platform", "android-36", "android.jar"); ENV["JAVA_HOME"] = os.path.dirname(J); java = os.path.join(J, "java")
RD = os.path.join(T, "reader"); RB = os.path.join(RD, "built"); TRIAL = "--trial" in sys.argv
def names(b):
    """Every class a compiled class refers to."""
    n, i, k, text, cls = struct.unpack(">H", b[8:10])[0], 10, 1, {}, []
    while k < n:
        t = b[i]
        if t == 1: l = struct.unpack(">H", b[i + 1:i + 3])[0]; text[k] = b[i + 3:i + 3 + l].decode("utf8", "replace"); i += 3 + l
        elif t in (7, 8, 16, 19, 20): cls += [struct.unpack(">H", b[i + 1:i + 3])[0]] if t == 7 else []; i += 3
        elif t == 15: i += 4
        elif t in (5, 6): i += 9; k += 1
        else: i += 5
        k += 1
    return {text[c].strip("[").removeprefix("L").rstrip(";") for c in cls if c in text}
def reader():
    """Packs Google's offline text reader once: only the code it uses, without its usage-reporting module (java-quiet takes that place)."""
    if os.path.exists(os.path.join(RB, "done")): return
    shutil.rmtree(RB, ignore_errors=True); os.makedirs(os.path.join(RB, "res")); os.makedirs(os.path.join(RB, "gen")); os.makedirs(os.path.join(RB, "cls"))
    code, jni, root = {}, {}, []
    for f in sorted(glob.glob(os.path.join(RD, "*.?ar"))):
        z, a = zipfile.ZipFile(f), os.path.basename(f).split("__")[1]
        for n in z.namelist():
            if n.startswith("jni/arm64-v8a/") and n.endswith(".so"): jni["lib/" + n[4:]] = z.read(n)
            if n.startswith("assets/mlkit") and not n.endswith("/"): jni[n] = z.read(n)
        j = zipfile.ZipFile(io.BytesIO(z.read("classes.jar"))) if f.endswith(".aar") else z
        for n in j.namelist():
            if n.endswith(".class") and "META-INF" not in n and n != "module-info.class" and not re.match("com/google/android/datatransport/(runtime|cct)/", n):
                code[n[:-6]] = j.read(n)
                if re.match(r"text-recognition|play-services-mlkit|common-18|vision-|image-|transport-api", a): root.append(n[:-6])
        if re.match(r"core-1\.|activity-1|fragment-1|lifecycle-(runtime|viewmodel)-2|lifecycle-viewmodel-s|savedstate-1|play-services-base", a) and any(n.startswith("res/") for n in z.namelist()):
            d = os.path.join(RB, "x", a); [z.extract(n, d) for n in z.namelist() if re.match(r"res/[^/]+/.", n) and not re.match(r"res/values-(?!v\d)", n)]
            run(os.path.join(B, "aapt2"), "compile", "--dir", os.path.join(d, "res"), "-o", os.path.join(RB, "res", a + ".zip"))
    keep, todo = set(), root
    while todo:
        c = todo.pop()
        if c in code and c not in keep: keep.add(c); todo += names(code[c])
    with zipfile.ZipFile(os.path.join(RB, "reader.jar"), "w", zipfile.ZIP_DEFLATED) as z: [z.writestr(c + ".class", code[c]) for c in sorted(keep)]
    with zipfile.ZipFile(os.path.join(RB, "files.zip"), "w", zipfile.ZIP_DEFLATED) as z: [z.writestr(n, d) for n, d in sorted(jni.items())]
    run(os.path.join(J, "javac"), "-nowarn", "-Xlint:-options", "-source", "11", "-target", "11", "-cp", A + os.pathsep + os.path.join(RB, "reader.jar"), "-d", os.path.join(RB, "cls"), *glob.glob(os.path.join(H, "java-quiet", "**", "*.java"), recursive=True))
    run(java, "-Xmx1500m", "-cp", os.path.join(B, "lib", "d8.jar"), "com.android.tools.r8.D8", "--release", "--min-api", "33", "--lib", A, "--output", os.path.join(RB, "gen"), os.path.join(RB, "reader.jar"), *glob.glob(os.path.join(RB, "cls", "**", "*.class"), recursive=True))
    shutil.rmtree(os.path.join(RB, "x")); open(os.path.join(RB, "done"), "w").close()
reader()
W = os.path.join(O, "trial" if TRIAL else "build"); shutil.rmtree(W, ignore_errors=True); os.makedirs(os.path.join(W, "assets")); os.makedirs(os.path.join(W, "cls"))
if TRIAL: shutil.copytree(os.path.join(ROOT, "work", "receipts"), os.path.join(W, "assets", "trial"))
else: open(os.path.join(W, "assets", "index.html"), "w", encoding="utf-8").write(page())
run(os.path.join(B, "aapt2"), "compile", "--dir", os.path.join(H, "res"), "-o", os.path.join(W, "res.zip"))
run(os.path.join(B, "aapt2"), "link", "-o", os.path.join(W, "a.apk"), "-I", A, "--manifest", os.path.join(H, "test", "trial", "AndroidManifest.xml") if TRIAL else os.path.join(H, "AndroidManifest.xml"), "-A", os.path.join(W, "assets"), "-0", "tflite", "--auto-add-overlay",
    "--java", os.path.join(W, "gen"), "--extra-packages", "androidx.activity:androidx.core:androidx.fragment:androidx.lifecycle.runtime:androidx.lifecycle.viewmodel:androidx.savedstate:com.google.android.gms.base:com.google.android.gms.common", *[x for f in sorted(glob.glob(os.path.join(RB, "res", "*.zip"))) for x in ("-R", f)], os.path.join(W, "res.zip"))
run(os.path.join(J, "javac"), "-nowarn", "-Xlint:-options", "-source", "11", "-target", "11", "-encoding", "utf-8", "-cp", A + os.pathsep + os.path.join(RB, "reader.jar"), "-d", os.path.join(W, "cls"), *glob.glob(os.path.join(W, "gen", "**", "*.java"), recursive=True),
    *([os.path.join(H, "java", "bd", "myfinancials", "Reader.java"), os.path.join(H, "test", "trial", "Trial.java")] if TRIAL else glob.glob(os.path.join(H, "java", "**", "*.java"), recursive=True)))
run(java, "-cp", os.path.join(B, "lib", "d8.jar"), "com.android.tools.r8.D8", "--release", "--min-api", "33", "--lib", A, "--classpath", os.path.join(RB, "reader.jar"), "--output", W, *glob.glob(os.path.join(W, "cls", "**", "*.class"), recursive=True))
with zipfile.ZipFile(os.path.join(W, "a.apk"), "a", zipfile.ZIP_DEFLATED) as z: 
    z.write(os.path.join(W, "classes.dex"), "classes.dex")
    for i, f in enumerate(sorted(glob.glob(os.path.join(RB, "gen", "*.dex"))), 2): z.write(f, f"classes{i}.dex")
    with zipfile.ZipFile(os.path.join(RB, "files.zip")) as q:
        for n in q.namelist(): z.writestr(n, q.read(n), compress_type=zipfile.ZIP_STORED if n.startswith("assets") else zipfile.ZIP_DEFLATED)
run(os.path.join(B, "zipalign"), "-f", "-P", "16", "4", os.path.join(W, "a.apk"), os.path.join(W, "b.apk"))
key, pw = os.path.join(H, "signing", "key.p12"), os.path.join(H, "signing", "password.txt")
if not os.path.exists(key):   # made once: updates must be signed with the same key
    os.makedirs(os.path.dirname(key), exist_ok=True); open(pw, "w").write(secrets.token_urlsafe(24))
    run(os.path.join(J, "keytool"), "-genkeypair", "-keystore", key, "-storetype", "PKCS12", "-storepass:file", pw, "-alias", "app", "-keyalg", "RSA", "-keysize", "3072", "-validity", "18000", "-dname", "CN=My Financials")
apk = os.path.join(O, "trial.apk" if TRIAL else "My Financials.apk")
run(java, "-jar", os.path.join(B, "lib", "apksigner.jar"), "sign", "--ks", key, "--ks-pass", "file:" + pw, "--v4-signing-enabled", "false", "--out", apk, os.path.join(W, "b.apk"))
run(java, "-jar", os.path.join(B, "lib", "apksigner.jar"), "verify", "--verbose", apk)
run(os.path.join(B, "aapt2"), "dump", "badging", apk)
