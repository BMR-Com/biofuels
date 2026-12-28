"""Copies the free official data the US Commodity Desk already collects, so this desk holds its own copy:
  EIA (API)      feedstock use, plant capacity, Monthly Energy Review biofuels, spot diesel and jet  -> data/eia/*.json
  MPOB           Malaysian palm oil stocks, output, exports, palm and soybean oil prices, USDA palm balances -> data/world/palm.json
  USDA NASS      monthly crush, soybean oil output and stocks (Fats and Oils) -> data/usda/fats_oils.json
  USDA WASDE     every soybean oil balance by month of report -> data/usda/soyoil_wasde.json
  USDA GATS      US imports of used cooking oil, tallow, canola, soybean and palm oil by country -> data/trade/us_imports.json
  CFTC           fund position in soybean oil -> data/world/cot_zl.json
  NOAA           monthly rain over Sumatra and Kalimantan -> data/world/palm_rain.json
A block is replaced only by one that reads properly and is not older."""
import gzip, io, json, os, sys
from pathlib import Path
import pandas as pd
import requests
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, write_json, read_json, run  # noqa: E402

BASE = "https://raw.githubusercontent.com/BMR-Com/US-commodity-desk/main/data/"


def raw(p):
    if os.environ.get('DESK_LOCAL'):      # testing from a local copy
        return (Path(os.environ['DESK_LOCAL']) / p).read_bytes()
    r = requests.get(BASE + p, timeout=90); r.raise_for_status(); return r.content


def newer(path, obj):
    old = read_json(path, {}) or {}
    if (old.get("asof") or "") <= (obj.get("asof") or ""):
        write_json(path, obj); return obj["asof"]
    print("kept the newer copy of", path); return old["asof"]


def eia():
    d = json.loads(raw("energy/biofuels.json")); a = {}
    for k in ("feedstocks", "capacity", "mer", "spot"):
        if d.get(k, {}).get("series"):
            a[k] = newer(DATA / "eia" / f"{k}.json", d[k])
    print(a); return a["feedstocks"]


def palm():
    q = json.loads(raw("palm/palm.json"))
    return newer(DATA / "world" / "palm.json", {"asof": q["asof"], "series": q["series"], "weekly": q["prices"]["weekly"], "table": q["table"][-14:], "world": q["world"],
                                                "last": {k: q["prices"][k] for k in ("fcpo", "pogo", "soyoil_usd", "soy_palm")}})


def fats():
    o = pd.read_csv(io.BytesIO(gzip.decompress(raw("grains/raw/fats_oils/oil.csv.gz")))); s = pd.read_csv(io.BytesIO(gzip.decompress(raw("grains/raw/fats_oils/soybeans.csv.gz"))))
    pick = {"prod": "OIL, SOYBEAN, CRUDE - PRODUCTION, MEASURED IN LB", "crude": "OIL, SOYBEAN, ONSITE & OFFSITE, CRUDE - STOCKS, MEASURED IN LB",
            "refined": "OIL, SOYBEAN, ONSITE & OFFSITE, ONCE REFINED - STOCKS, MEASURED IN LB"}
    g = lambda d: {f"{int(y)}-{int(m):02d}": float(v) for y, m, v in zip(d.year, d.month, d.value)}
    x = {k: g(o[o.short_desc == n]) for k, n in pick.items()}
    out = {"prod": [[m, round(v / 1e6)] for m, v in sorted(x["prod"].items())],
           "stocks": [[m, round((v + x["refined"][m]) / 1e6)] for m, v in sorted(x["crude"].items()) if m in x["refined"]],
           "crush": [[m, round(v * 2000 / 60 / 1e6, 1)] for m, v in sorted(g(s).items())]}
    return newer(DATA / "usda" / "fats_oils.json", {"asof": out["stocks"][-1][0], "unit": "million lb; crush million bu", "series": out})


def wasde():
    r = requests.get("https://raw.githubusercontent.com/BMR-Com/wasde-analytics/main/data/Oil,_Soybean.json", timeout=90); r.raise_for_status()
    D = r.json()["data"]; al = {"biofuel": ("Biofuel", "Biodiesel", "Methyl Ester", "For methyl ester", "For Methyl Ester"), "stocks": ("Ending stocks",),
         "prod": ("Production",), "imports": ("Imports",), "exports": ("Exports",), "food": ("Food, Feed & other Industrial",), "price": ("Avg. Farm Price", "Avg. farm price")}
    out = {}
    for k, names in al.items():
        for key, v in D.items():
            c, a, y = key.split("||")[:3]
            if c == "United States" and a in names:
                for r in v:
                    out.setdefault(y, {}).setdefault(k, {})[f"{r['forecastYear']}-{r['forecastMonth']:02d}"] = r["value"]
    out = {y: {k: [[m, x] for m, x in sorted(v.items())] for k, v in d.items()} for y, d in sorted(out.items())}
    return newer(DATA / "usda" / "soyoil_wasde.json", {"asof": max(v[-1][0] for d in out.values() for v in d.values()), "unit": "million lb", "years": out})


def imports():
    d = json.loads(raw("energy/biofuels_trade.json"))
    return newer(DATA / "trade" / "us_imports.json", d)


def cot():
    c = json.loads(raw("cot_desk/ZL.json")); s = c["series"]
    return newer(DATA / "world" / "cot_zl.json", {"asof": c["date"], "net": c["cats"]["mm"]["N"], "chg4": c["cats"]["mm"]["dN4"], "pct3": c["cats"]["mm"]["pct"]["y3"], "oi": c["oi"],
                                                  "series": [[d, n] for d, n in zip(s["date"], s["mm_n"])][-260:]})


def rain():
    r = pd.read_csv(io.BytesIO(raw("enso/rain_regions.csv"))); r = r[r.region == "Sumatra-Kalimantan palm"].copy()
    clim = r[(r.year >= 1991) & (r.year <= 2020)].groupby("month").mm_day.mean(); r["pct"] = 100 * r.mm_day / r.month.map(clim)
    v = [[f"{int(y)}-{int(m):02d}", round(p)] for y, m, p in zip(r.year, r.month, r.pct) if y >= 2014]
    return newer(DATA / "world" / "palm_rain.json", {"asof": v[-1][0], "unit": "% of 1991-2020 normal", "data": v})


if __name__ == "__main__":
    ok = [run(n, f) for n, f in (("eia_copy", eia), ("palm", palm), ("fats_oils", fats), ("soyoil_wasde", wasde), ("us_imports", imports), ("cot_zl", cot), ("palm_rain", rain))]
    sys.exit(0 if any(ok) else 1)
