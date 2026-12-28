"""Free official trade and output data the desk adds to the US picture.
  anp    : Brazil biodiesel output by month (ANP open data) -> data/trade/brazil_bd.json
New months are merged into the stored file, so a short answer never removes history.
US feedstock imports come from USDA through the US Commodity Desk (desk_copy.py)."""
import io, re, sys, datetime as dt
from pathlib import Path
import pandas as pd
import requests
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, write_json, read_json, run  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}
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
        if vc is None or "ANO" not in d or "MES" not in d or len(d) < 60:
            continue
        d["m"] = d.MES.astype(str).str.upper().str[:3].map(MES); d["v"] = pd.to_numeric(d[vc], errors="coerce")
        g = d.dropna(subset=["m"]).groupby(["ANO", "m"]).v.sum()
        s = {f"{int(y)}-{int(m):02d}": round(v / 1000, 1) for (y, m), v in g.items() if v > 0}
        old = (read_json(DATA / "trade" / "brazil_bd.json", {}) or {}).get("data", {}); old.update(s)
        write_json(DATA / "trade" / "brazil_bd.json", {"unit": "1000 m3", "asof": max(old), "data": dict(sorted(old.items()))}); return max(old)
    raise RuntimeError("no usable ANP file")


if __name__ == "__main__":
    sys.exit(0 if run("brazil_biodiesel", anp) else 1)
