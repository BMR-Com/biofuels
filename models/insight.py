"""The desk's reading of the numbers, rebuilt from data on every run. Writes data/model/insight.json:
  parity   what a soybean oil biodiesel plant can afford to pay for oil, split into fuel, credits, tax credit and costs
  bank     credits needed, made and left over (EPA)
  points   each piece of evidence with a rule-based direction for soybean oil (+1 supports, -1 weighs, 0 neutral)
  lead     the summary paragraph; mix, stocks and world blocks for the charts"""
import json, sys, datetime as dt
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "pipelines"))
from common import write_json, read_json, run  # noqa: E402

A = json.loads((DATA / "manual" / "assumptions.json").read_text())
J = lambda p: read_json(DATA / p, {}) or {}
MN = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
mon = lambda m: f"{MN[int(m[5:7]) - 1]} {m[:4]}"
day = lambda d: f"{int(d[8:10])} {MN[int(d[5:7]) - 1]}"


def parity(m):
    i = m["inputs"]; z = A["z45"]; p = next(x for x in A["pathways"] if x["id"] == "soy_bd"); lb = A["lb_per_gal"]["BD"] / 100
    z45 = z["max_per_gal"] * z["inflation_factor"] * (z["threshold"] - p["ci_45z"]) / z["threshold"]
    parts = [["Diesel value", i["ulsd"] / lb], ["D4 credits", i["d4"] * A["ev"]["BD"] / lb], ["45Z tax credit", z45 / lb], ["Glycerin", A["coproduct_per_gal"]["BD"] / lb], ["Running costs", -A["opex_per_gal"]["BD"] / lb]]
    can = sum(x[1] for x in parts); h = m["history"]; k = {n: dict(map(tuple, h[n])) for n in ("zl", "ho", "d4") if n in h}
    hist = [[d, round((k["ho"][d] + k["d4"][d] * 1.5 + A["coproduct_per_gal"]["BD"] - A["opex_per_gal"]["BD"]) / lb, 1), round(v, 1), round(k["ho"][d] / lb, 1)]
            for d, v in k["zl"].items() if k["d4"].get(d) and k["ho"].get(d) and v]
    wk = {}
    for r in hist:
        wk[dt.date.fromisoformat(r[0]).isocalendar()[:2]] = r
    return {"parts": [[n, round(v, 1)] for n, v in parts], "can_pay": round(can, 1), "price": i["zl_c_lb"], "gap": round(can - i["zl_c_lb"], 1),
            "no_tax": round(can - z45 / lb, 1), "hist": list(wk.values()), "d4_date": J("prices/latest.json")["prices"]["RN4"]["date"], "sens": {"diesel10": round(.10 / lb, 1), "rin10": round(.15 / lb, 1), "tax10": round(.10 / lb, 1)}}


def bank():
    b, e = J("model/balance.json"), J("rfs/emts.json"); yr = max(y for y, v in b["years"].items() if v.get("D4_ytd_bn")); y = b["years"][yr]; av = e.get("available", {}); left = lambda q: (lambda d: (d.get("separated_unlocked", 0) + d.get("assigned_unlocked", 0)) / 1e9)(av.get(q, {}).get("D4", {}))
    prev = str(int(yr) - 1); cum, s = [], 0
    for p in b["d4_monthly"]:
        if p[0].startswith(yr):
            s += p[1] / 1e9; cum.append([p[0], round(s, 3)])
    nxt = b["years"].get(str(int(yr) + 1), {})
    return {"year": yr, "need": y["rvo_bbd"], "made": y["D4_ytd_bn"], "through": y["D4_last"], "pace": y["D4_pace_full_year_bn"], "short": round(y["D4_pace_full_year_bn"] - y["rvo_bbd"], 2), "prev": prev,
            "left_prev": round(left(prev), 2), "cum": cum, "avg": y["D4_avg_month_ytd_bn"], "next_need": nxt.get("rvo_bbd"), "next_month_need": round(nxt["rvo_bbd"] / 12, 2) if nxt.get("rvo_bbd") else None, "asof": e.get("asof")}


def main():
    m = J("model/margins.json"); L = J("prices/latest.json")["prices"]; P = parity(m); B = bank(); pts = []
    add = lambda k, s, t, x: pts.append({"k": k, "s": s, "t": t, "x": x})
    zl = pd.Series(dict(map(tuple, m["history"]["zl"]))); mo = 100 * (zl.iloc[-1] / zl.iloc[-22] - 1); hi, lo = zl.iloc[-252:].max(), zl.iloc[-252:].min()
    d4 = pd.Series(dict(map(tuple, m["history"]["d4"]))).dropna(); d4m = d4.iloc[-1] - d4.iloc[-22]
    add("Plant margins", 1 if P["gap"] > 8 else -1 if P["gap"] < 0 else 0, f"A plant can pay {P['can_pay']:.0f}¢ for oil that costs {P['price']:.0f}¢", f"Diesel is worth {P['parts'][0][1]:.0f}¢ a pound of oil and credits another {P['parts'][1][1]:.0f}¢. The {P['gap']:.0f}¢ cushion says plants want more oil, not less.")
    add("Mandate", 1 if B["short"] < -.3 else -1 if B["short"] > .3 else 0, f"{B['year']} is running {abs(B['short']):.1f} billion credits {'short of' if B['short'] < 0 else 'over'} the target", f"{B['made']:.2f} billion D4 credits were made through {mon(B['through'])} against {B['need']:.2f} billion required for the year. {B['next_need']:.2f} billion is due in {int(B['year']) + 1}.")
    add("Leftover credits", -1 if B["left_prev"] > abs(min(B["short"], 0)) else 1, f"{B['left_prev']:.1f} billion unused {B['prev']} credits are still on EPA's books", f"On paper that {'covers' if B['left_prev'] > abs(B['short']) else 'does not cover'} the {B['year']} gap; old credits may meet up to a fifth of a year's duty. EPA pushed back the {B['prev']} deadline, so some are still needed for {B['prev']} itself.")
    add("Credit price", 1 if d4m > .1 else -1 if d4m < -.1 else 0, f"D4 credits at ${d4.iloc[-1]:.2f}, {'down' if d4m < 0 else 'up'} {abs(d4m) * 100:.0f}¢ in a month", f"Settled {day(P['d4_date'])}. Each 10¢ on the credit moves what a plant can pay by {P['sens']['rin10']:.0f}¢ a pound.")
    w = J("usda/soyoil_wasde.json").get("years", {}); y = max(w) if w else None; b2 = J("model/balance.json"); use = b2.get("eia_soy_12m_bn_lb")
    if y and use:
        t = w[y]["biofuel"][-1][1] / 1000; g = 100 * (t / use - 1); last = J("eia/feedstocks.json")["series"]["Soybean oil"][-1]
        add("Biofuel use of soybean oil", 1 if last[1] * 12 / 1000 > use * 1.05 else 0, f"USDA needs {t:.1f} billion pounds in {y}; the last 12 months used {use:.1f}", f"That is a {g:.0f}% jump, or {t / 12:.2f} billion a month. {mon(last[0])} used {last[1] / 1000:.2f} billion, so the forecast still has to be earned.")
    f = J("usda/fats_oils.json").get("series", {})
    if f:
        S = dict(map(tuple, f["stocks"])); k = max(S); ly = f"{int(k[:4]) - 1}{k[4:]}"; pm = sorted(S)[-2]; c = 100 * (S[k] / S[ly] - 1); q = 100 * (S[k] / S[pm] - 1)
        add("US stocks", -1 if c > 8 else 1 if c < -8 else 0, f"Soybean oil stocks {S[k] / 1000:.2f} billion pounds at the end of {mon(k)}", f"{'Up' if q > 0 else 'Down'} {abs(q):.0f}% in a month and {abs(c):.0f}% {'above' if c > 0 else 'below'} a year earlier, after {'a record' if f['crush'][-1][1] == max(x[1] for x in f['crush']) else 'a'} crush of {f['crush'][-1][1]:.0f} million bushels.")
    pw = J("world/palm.json")
    if pw:
        sp, tb = pw["last"]["soy_palm"], pw["table"][-1]; st = pd.Series(pw["series"]["stocks"]["vals"], index=pw["series"]["stocks"]["month"]).dropna()
        add("Palm oil price", 1 if sp["last"] < sp["med5y"] * .75 else -1 if sp["last"] > sp["med5y"] * 1.25 else 0, f"Soybean oil costs ${sp['last']:.0f} a tonne more than palm", f"The five-year middle is ${sp['med5y']:.0f}. {'A narrow gap gives buyers such as India less reason to switch to palm.' if sp['last'] < sp['med5y'] else 'A wide gap pushes buyers such as India toward palm.'}")
        rec = st.iloc[-1] >= st.max(); add("Palm stocks", -1 if rec or tb["stocks"] > 2.6e6 else 1 if tb["stocks"] < 1.7e6 else 0, f"Malaysia holds {tb['stocks'] / 1e6:.1f} million tonnes of palm oil{', a record' if rec else ''}", f"End of {mon(tb['m'])}. Output was {tb['prod'] / 1e6:.2f} million tonnes and exports {tb['exports'] / 1e6:.2f} million.")
    r = J("world/palm_rain.json").get("data", [])
    if r:
        x = [v for _, v in r[-6:]]; av = sum(x) / len(x); worst = min(r[-6:], key=lambda t: t[1])
        add("El Niño and palm", 1 if av < 90 else 0, f"Sumatra and Kalimantan rain averaged {av:.0f}% of normal over six months", f"The driest month was {mon(worst[0])} at {worst[1]}%. Growers expect stressed palms to yield less about nine months later. Our own check on Malaysian output found no dependable link, so treat this as a risk.")
    c = J("world/cot_zl.json")
    if c:
        add("Funds", 1 if c["pct3"] < 15 else -1 if c["pct3"] > 85 else 0, f"Funds are {'short' if c['net'] < 0 else 'long'} {abs(c['net']):,.0f} soybean oil contracts", f"As of {day(c['asof'])}. That is higher than {c['pct3']:.0f}% of the past three years, so positioning is not stretched." if 15 <= c["pct3"] <= 85 else f"As of {day(c['asof'])}. That is an extreme for the past three years.")
    up, dn = sum(p["s"] > 0 for p in pts), sum(p["s"] < 0 for p in pts); n = up - dn
    view = "Bullish" if n >= 4 else "Mildly bullish" if n >= 2 else "Bearish" if n <= -4 else "Mildly bearish" if n <= -2 else "Mixed"
    lead = (f"Soybean oil is at {P['price']:.1f}¢, {'down' if mo < 0 else 'up'} {abs(mo):.0f}% in a month and {100 * (P['price'] - lo) / (hi - lo):.0f}% of the way up its one-year range. "
            f"A biodiesel plant could pay about {P['can_pay']:.0f}¢ at today's diesel and credit prices, so plant economics are not what is holding the price back. "
            + (f"Policy is the open question: the {B['year']} mandate is running {abs(B['short']):.1f} billion credits short, though up to {B['left_prev']:.1f} billion left over from {B['prev']} could help fill the hole, and EPA has not said whether waived volumes will be added back." if B["short"] < 0 and B["left_prev"] > abs(B["short"]) else ""))
    out = {"asof": m["asof"], "view": view, "n_up": up, "n_dn": dn, "lead": lead, "points": pts, "parity": P, "bank": B, "month_chg": round(mo, 1), "range": [round(lo, 2), round(hi, 2)], "d4_chg": round(d4m, 3)}
    write_json(DATA / "model" / "insight.json", out)
    return m["asof"]


if __name__ == "__main__":
    sys.exit(0 if run("model_insight", main) else 1)
