"""Fetch NCAA D-I team shooting stats from barttorvik.com and write data.js.

Usage:  python -I build_data.py [year]     (year = season end, e.g. 2027 for 2026-27)
"""
import csv, io, json, sys, urllib.request, datetime, os

YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else (
    datetime.date.today().year + (1 if datetime.date.today().month >= 8 else 0))
UA = {"User-Agent": "Mozilla/5.0"}
OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def get_rows(url):
    req = urllib.request.Request(url, headers=UA)
    text = urllib.request.urlopen(req, timeout=60).read().decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text)))


def f(x):
    return round(float(x), 1)


ff = get_rows(f"https://barttorvik.com/{YEAR}_fffinal.csv")
res = get_rows(f"https://barttorvik.com/{YEAR}_team_results.csv")

# team_results: map team -> conf, record
rh = res[0]
ti, ci, wi = rh.index("team"), rh.index("conf"), rh.index("record")
meta = {r[ti]: (r[ci], r[wi]) for r in res[1:] if len(r) > wi}

# fffinal columns are positional (duplicate "Rk" headers):
# 5 FTR, 7 FTR D, 17 3P%, 19 3P% D, 21 2P%, 23 2P% D, 25 FT%, 27 FT% D, 29 3P rate, 31 3P rate D
def side(r, ftr, p3, p2, ft, r3):
    ftr, p3, p2, ft, r3 = (float(r[i]) for i in (ftr, p3, p2, ft, r3))
    rate3 = r3 / 100
    pts3 = 3 * rate3 * p3 / 100          # points per FGA from 3s
    pts2 = 2 * (1 - rate3) * p2 / 100    # points per FGA from 2s
    ptsft = (ftr / 100) * (ft / 100)     # points per FGA from FTs
    tot = pts3 + pts2 + ptsft
    return {
        "p2": round(p2, 1), "p3": round(p3, 1), "ft": round(ft, 1),
        "r2": round(100 - r3, 1), "r3": round(r3, 1), "ftr": round(ftr, 1),
        "s2": round(100 * pts2 / tot, 1), "s3": round(100 * pts3 / tot, 1),
        "sft": round(100 * ptsft / tot, 1),
    }

teams = []
for r in ff[1:]:
    if len(r) < 32 or not r[0]:
        continue
    conf, rec = meta.get(r[0], ("", ""))
    teams.append({
        "team": r[0], "conf": conf, "rec": rec,
        "off": side(r, 5, 17, 21, 25, 29),
        "def": side(r, 7, 19, 23, 27, 31),
    })

# Season schedule (no header). 1 date m/d/yy, 3 "N Team at N Team" / "vs.", 4 T-Rank line,
# 8 team A (away), 14 team B (home), 24 result "Winner, 80-70" when final
games = []
for r in get_rows(f"https://barttorvik.com/{YEAR}_super_sked.csv"):
    if len(r) < 25 or "/" not in r[1]:
        continue
    m, d, y = r[1].split("/")
    games.append([
        f"20{y}-{int(m):02d}-{int(d):02d}", r[8], r[14],
        1 if " vs. " in r[3] else 0, r[4], r[24],
    ])
games.sort(key=lambda g: g[0])

# Don't overwrite good data with a bad download (e.g. site returned a captcha page)
if len(teams) < 300:
    sys.exit(f"Only got {len(teams)} teams - keeping existing data.js")

payload = {
    "season": f"{YEAR-1}-{str(YEAR)[2:]}",
    "games": games,
    "updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    "source": "barttorvik.com",
    "teams": teams,
}
with open(os.path.join(OUT_DIR, "data.js"), "w", encoding="utf-8") as fh:
    fh.write("window.SHOT_DATA = " + json.dumps(payload, separators=(",", ":")) + ";\n")
print(f"Wrote {len(teams)} teams for {payload['season']}")
