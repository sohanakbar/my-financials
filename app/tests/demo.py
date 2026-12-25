"""Fills a new folder with invented data, to try the laptop app without real figures.

    python app/tests/demo.py work/demo          (password: sample data only)
    python app/main.py --data work/demo
"""
import calendar, datetime as dt, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vault

PW = "sample data only"


def month(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return dt.date(y, m + 1, 1)


def fill(folder):
    v = vault.Vault(folder)
    v.create(PW)
    rnd, today, ops, n = random.Random(7), dt.date.today(), [], [0]
    mood, had = [1], {"bank": 143000, "wallet": 2400, "cash": 1500}
    any_ = lambda a, b: round(rnd.uniform(a, b) * mood[0] / 10) * 10  # some months cost more than others

    checked = today - dt.timedelta(2)

    def tx(date, **k):
        n[0] += 1
        if date <= today:
            for ac, a in ((k["ac"], k["a"] if k["t"] == "in" else -k["a"]), (k.get("to"), k["a"])):
                if ac and date <= checked:
                    had[ac] += a
            ops.append({"c": "tx", "put": {"id": f"demo{n[0]}", "date": date.isoformat(), "at": n[0], **k}})
    for c in ("bank", "wallet", "cash"):
        ops.append({"c": "accounts", "put": {"id": c, "n": {"bank": "Bank", "wallet": "bKash", "cash": "Cash"}[c], "i": {"wallet": "phone"}.get(c, c), "ord": 0 if c == "bank" else 1 if c == "wallet" else 2}})
    first = month(today, -6)
    for c, a in had.items():
        ops.append({"c": "checks", "put": {"id": "k" + c, "date": (first - dt.timedelta(1)).isoformat(), "ac": c, "a": a, "at": 0}})
    for i in range(7):
        m, mood[0] = month(first, i), (1.1, .8, 1.35, .95, 1.5, 1.15, .9)[i]
        d = lambda x: m.replace(day=min(x, calendar.monthrange(m.year, m.month)[1]))
        out = lambda day, name, a, k, ac="bank", **o: tx(d(day), t="out", n=name, a=a, k=k, ac=ac, **o)
        tx(d(1), t="in", n="Salary", a=90000, k="salary", ac="bank", rec="sal", rm=f"{m:%Y-%m}")
        tx(d(1), t="move", n="To bKash", a=24000, ac="bank", to="wallet")
        for x in (3, 17):
            tx(d(x), t="move", n="Cash withdrawn", a=4000, ac="bank", to="cash")
        out(2, "House rent", 18000, "home", "wallet", rec="rent", rm=f"{m:%Y-%m}")
        out(8, "Internet", 1000, "net", "wallet", rec="net", rm=f"{m:%Y-%m}")
        out(6, "Electric bill", any_(1500, 2400), "util", "wallet")
        out(5, "Netflix", 900, "sub"); out(12, "Spotify", 350, "sub"); out(10, "Family support", 8000, "fam")
        for x in (3, 9, 15, 22):
            out(x, "Green Basket Grocery", any_(1400, 2600), "groc")
        for x in (4, 11, 16, 21, 25):
            out(x, rnd.choice(["Riverside Restaurant", "Food Corner", "Pizza Place"]), any_(350, 1300), "eat")
        for x in (5, 10, 17, 23):
            out(x, "Blue Cup Coffee", any_(220, 480), "coffee")
        for x in (4, 7, 13, 18, 20, 24):
            out(x, "Uber", any_(160, 420), "trans")
        for x in (6, 12, 19, 25):
            out(x, "Rickshaw", any_(60, 120), "trans", "cash"); out(x, "Vegetables", any_(250, 600), "groc", "cash")
        out(14, "City Pharmacy", any_(400, 1500), "health")
        name, k = (("Lotus Fashion", "cloth"), ("Home Kitchenware", "kit"), ("Skyline Cineplex", "fun"))[i % 3]
        out(19, name, any_(1800, 4200), k)
        tx(d(20), t="save", n="Emergency fund", a=10000, ac="bank", goal="g1", dir="gave")
    for c, a in had.items():
        ops.append({"c": "checks", "put": {"id": "n" + c, "date": checked.isoformat(), "ac": c, "a": round(a, 2), "at": 10 ** 6}})
    for i, name, want, base, pm in ((1, "Emergency fund", 150000, 20000, 10000), (2, "New laptop", 95000, 15000, 5000)):
        ops.append({"c": "goals", "put": {"id": f"g{i}", "n": name, "want": want, "base": base, "pm": pm, "ord": i}})
    start = first.isoformat()
    for r in ({"id": "sal", "t": "in", "n": "Salary", "a": 90000, "day": 1, "k": "salary", "ac": "bank"}, {"id": "rent", "t": "out", "n": "House rent", "a": 18000, "day": 2, "k": "home", "ac": "wallet"},
              {"id": "net", "t": "out", "n": "Internet", "a": 1000, "day": 8, "k": "net", "ac": "wallet"}):
        ops.append({"c": "recs", "put": {**r, "start": start}})
    ops.append({"c": "settings", "put": {"id": "setup", "v": 3}})
    ops.append({"c": "settings", "put": {"id": "want", "v": 20000}})
    for i in range(0, len(ops), 200):
        v.apply(ops[i:i + 200])


if __name__ == "__main__":
    if len(sys.argv) != 2 or os.path.exists(sys.argv[1]):
        sys.exit("Give the name of a new folder: python app/tests/demo.py work/demo")
    fill(sys.argv[1])
    print(f"Ready. Password: {PW}")
