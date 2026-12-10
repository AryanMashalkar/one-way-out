"""Make (or score) the 20-street precision check.

    python scripts/precision_sheet.py make    -> results/precision_check.csv (fill the last two columns)
    python scripts/precision_sheet.py score   -> counts the filled rows and prints the precision

For each street a person opens the Street View link, walks the pocket behind the flagged road, and writes
`real` (it has one way out), `not_real` (there is a second way out) or `unclear`, plus a short note.
Sample: 20 streets, every second one of the 48 the city table omits and the rest evenly spaced.
"""
import csv, sys
from pathlib import Path
import relate


def dec(s):  # Google polyline, precision 5
    out, i, la, lo = [], 0, 0, 0
    while i < len(s):
        for k in (0, 1):
            sh = r = 0
            while True:
                b = ord(s[i]) - 63; i += 1; r |= (b & 31) << sh; sh += 5
                if b < 32: break
            d = ~(r >> 1) if r & 1 else r >> 1
            if k == 0: la += d
            else: lo += d
        out.append((la / 1e5, lo / 1e5))
    return out

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "precision_check.csv"

def make():
    db = relate.connect(str(ROOT / "store" / "berkeley.rl"), read_only=True)
    rows = list(csv.DictReader(open(ROOT / "results" / "berkeley_not_in_city_table.csv", encoding="utf-8")))
    pick = [rows[round(i * (len(rows) - 1) / 19)] for i in range(20)]
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["street", "homes_behind", "street_view_link", "verdict", "note"])
        for r in pick:
            pts = [p for g in db.execute("MATCH ()-[x:ROAD]->() WHERE x.name = $n AND x.single_route RETURN x.geom AS g", {"n": r["street"]}) for p in dec(g["g"])]
            la, lo = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            w.writerow([r["street"], r["homes_on_single_route_segments"], f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={la:.6f},{lo:.6f}", "", ""])
    print("wrote", OUT)

def score():
    rows = [r for r in csv.DictReader(open(OUT, encoding="utf-8")) if r["verdict"].strip()]
    n = {k: sum(r["verdict"].strip() == k for r in rows) for k in ("real", "not_real", "unclear")}
    d = n["real"] + n["not_real"]
    print(n, f"precision {n['real']}/{d} = {n['real'] / d:.0%} (unclear excluded)" if d else "nothing filled in")

if __name__ == "__main__":
    {"make": make, "score": score}[sys.argv[1]]()
