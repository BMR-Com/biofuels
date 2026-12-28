"""Free official trade and output data the desk adds to the US picture.
  census : US imports by country and month - used cooking oil, tallow, canola oil, soybean oil, palm oil (Census API)
  anp    : Brazil biodiesel output by month (ANP open data)
New months are merged into the stored file, so a short answer never removes history. Output data/trade/{us_imports,brazil_bd}.json"""
import io, re, sys, datetime as dt
from pathlib import Path
import pandas as pd
import requests
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, write_json, read_json, run  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}
HS = {"uco": ["1518004000"], "tallow": ["1502100020", "1502100040", "1502900000"], "canola": ["1514110000", "1514190000", "1514199000"],
      "soyoil": ["1507100000", "1507904020", "1507904050"], "palm": ["1511100000", "1511900000"]}
API = "https://api.census.gov/data/timeseries/intltrade/imports/hs"


def census():
    out = read_json(DATA / "trade" / "us_imports.json", {}) or {}
    ser, y1 = out.get("series", {}), dt.date.today().year
    y0 = y1 - 1 if ser else 2021
    for k, codes in HS.items():
        got = {}
        for h in codes:
            for y in range(y0, y1 + 1):
                r = requests.get(API, params={"get": "CTY_NAME,GEN_QY1_MO,UNIT_QY1,GEN_VAL_MO", "I_COMMODITY": h, "COMM_LVL": "HS10", "time": str(y)}, headers=UA, timeout=90)
                if r.status_code != 200 or not r.text.strip().startswith("["):
                    print("census", k, h, y, r.status_code, r.text[:120].replace("\n", " ")); continue
                j = r.json(); H = j[0]
                for row in j[1:]:
                    d = dict(zip(H, row)); m = d["time"]; q = float(d["GEN_QY1_MO"] or 0) * (1 if d["UNIT_QY1"] == "KG" else 1000 if d["UNIT_QY1"] in ("T", "TON") else 1) / 1e6
                    got.setdefault(m, {}); c = d["CTY_NAME"].title(); got[m][c] = got[m].get(c, 0) + q
        print("census", k, len(got), max(got) if got else None, got.get(max(got), {}).get("Total For All Countries") if got else None)
        s = ser.setdefault(k, {})
        for m, v in got.items():
            tot = v.get("Total For All Countries")
            if tot:
                top = sorted(((c, x) for c, x in v.items() if x > 0 and c != "Total For All Countries" and c not in GROUPS), key=lambda t: -t[1])[:8]
                s[m] = {"total": round(tot, 2), "by": {c: round(x, 2) for c, x in top}}
    if not any(ser.values()):
        raise RuntimeError("no census rows")
    write_json(DATA / "trade" / "us_imports.json", {"unit": "1000 t", "asof": max(max(v) for v in ser.values() if v), "series": {k: dict(sorted(v.items())) for k, v in ser.items()}})
    return max(max(v) for v in ser.values() if v)


GROUPS = {"Nafta", "Usmca (Nafta)", "European Union", "Euro Area", "Oecd", "Opec", "Asia", "Europe", "North America", "South America", "Africa", "Asean", "Apec",
          "Pacific Rim Countries", "Nato", "Lafta", "Twenty Latin American Republics", "Cacm", "Australia And Oceania", "Central America", "Advanced Technology"}
MES = {m: i + 1 for i, m in enumerate("JAN FEV MAR ABR MAI JUN JUL AGO SET OUT NOV DEZ".split())}


def anp():
    page = "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/producao-de-biocombustiveis"
    t = requests.get(page, headers=UA, timeout=90).text
    links = [x for x in re.findall(r'href="([^"]+\.csv)"', t) if "biodiesel" in x.lower()]
    print("anp links", links[:12])
    links = [x for x in links if "materia" not in x.lower()] + [x for x in links if "materia" in x.lower()]
    for u in links:
        r = requests.get(u, headers=UA, timeout=120); r.encoding = "utf-8"
        try:
            d = pd.read_csv(io.StringIO(r.text), sep=";", decimal=",", thousands=".")
        except Exception as e:
            print("anp", u, type(e).__name__); continue
        d.columns = [c.strip().upper().replace("Ê", "E").replace("Ç", "C").replace("Ã", "A") for c in d.columns]; print(u, d.shape, d.columns.tolist()); print(d.tail(2).to_string())
        vc = next((c for c in d.columns if "PRODU" in c and c != "PRODUTO" and c != "PRODUTOR"), None)
        if vc is None or "ANO" not in d or "MES" not in d or len(d) < 500:
            continue
        d["m"] = d.MES.astype(str).str.upper().str[:3].map(MES); d["v"] = pd.to_numeric(d[vc], errors="coerce")
        g = d.dropna(subset=["m"]).groupby(["ANO", "m"]).v.sum()
        s = {f"{int(y)}-{int(m):02d}": round(v / 1000, 1) for (y, m), v in g.items() if v > 0}
        old = (read_json(DATA / "trade" / "brazil_bd.json", {}) or {}).get("data", {}); old.update(s)
        write_json(DATA / "trade" / "brazil_bd.json", {"unit": "1000 m3", "asof": max(old), "data": dict(sorted(old.items()))}); return max(old)
    raise RuntimeError("no usable ANP file")


if __name__ == "__main__":
    a = run("us_imports", census); b = run("brazil_biodiesel", anp)
    sys.exit(0 if a and b else 1)
