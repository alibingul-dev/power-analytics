"""Yunanistan DAM aylık fiyat görünümü — TR motorunun (engine18, fuel modu) birebir taşınması.
Fiyat ≈ k × G. G = AB gazı (€/MWh_el, %52 verim), k = fiyat/G. Tavan yok (AB uyumlu tavan aylık ortalamayı bağlamaz), kur yok (€).
Walk-forward: tahmin günü t'de yalnız <= t verisi. İlk tahmin günü 2017-12, son 2026-11.
"""
import json, math, statistics as st, sys
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data import PRICE, GAS, FX, PRICE_MTD, parse

P, Gs, F = parse(PRICE), parse(GAS), parse(FX)
KEYS = sorted(P)
Y0 = int(KEYS[0][:4])
USD = [P[k] for k in KEYS]                 # isim TR motoruyla uyum için; birim €/MWh
def ym(i): return Y0 + i // 12, i % 12 + 1
def idx(y, m): return (y - Y0) * 12 + m - 1
def key(i): y, m = ym(i); return f"{y}-{m:02d}"
MMBTU_MWH = 3.412; EFF = 0.52
GU, GAS_CARRY = [], []
for k in KEYS:
    kk = k if k in Gs else max(x for x in Gs if x <= k)        # Kas-26 gazı yok → Eki-26 taşınır
    fx = F.get(k, F[max(x for x in F if x <= k)])
    GU.append(Gs[kk] / fx * MMBTU_MWH / EFF); GAS_CARRY.append(kk != k)
LAST = len(KEYS) - 1; END = idx(2028, 12)
ORIG = list(range(idx(2017, 12), LAST + 1)); Z = 0.6745
BUCK = [(1, 1, "1 ay"), (2, 3, "2–3 ay"), (4, 6, "4–6 ay"), (7, 12, "7–12 ay"), (13, 24, "13–24 ay")]
def bucket(h): return next((l for a, b, l in BUCK if a <= h <= b), "25+ ay")


def shape_at(t, years=3):
    r = {m: [] for m in range(1, 13)}
    for i in range(6, t - 5 + 1):
        r[ym(i)[1]].append(USD[i] / (sum(USD[i - 6:i + 6]) / 12))
    sh = {m: st.mean(v[-years:]) for m, v in r.items()}
    a = st.mean(sh.values()); return {m: v / a for m, v in sh.items()}


def resid(m, sh): return math.log(USD[m] / (sh[ym(m)[1]] * st.mean(USD[m - 12:m])))
def sigma_at(t, sh, win=36): return st.pstdev([resid(i, sh) for i in range(max(12, t - win + 1), t + 1)])


def forecast(t, w0, prev, rk=0.92, rg=0.95):
    sh = shape_at(t); sig = sigma_at(t, sh)
    Dt = USD[t] / sh[ym(t)[1]]
    k12 = st.mean(USD[i] / GU[i] for i in range(t - 11, t + 1))
    kLR = st.median(USD[i] / GU[i] for i in range(0, t + 1))
    Gb = st.mean(GU[max(0, t - 35):t + 1])
    past = [(math.log(USD[j] / v["base"]), v["sig_h"]) for s, (fc, _) in prev.items() for j, v in fc.items() if j <= t]
    kb, skew = 1.0, 0.0
    if len(past) >= 20:
        zs = [e / s for e, s in past]; kb = max(1.0, st.median(abs(z) for z in zs) / Z); skew = st.median(zs)
    out = {}
    for j in range(t + 1, END + 1):
        h = j - t; m = ym(j)[1]
        Lh = (k12 * rk ** h + kLR * (1 - rk ** h)) * (GU[t] * rg ** h + Gb * (1 - rg ** h))
        w = w0 ** h
        base = sh[m] * (w * Dt + (1 - w) * Lh)
        sig_h = sig * math.sqrt(min(h, 36) / 12)
        lo = base * math.exp(-Z * sig_h * kb); hi = base * math.exp(Z * sig_h * kb)   # simetrik log bant: tavansız piyasada çarpık bant patlıyor (test 16 Ara)
        out[j] = dict(lo=lo, base=base, hi=hi, w=base, sig_h=sig_h)
    return out, dict(k12=k12, kLR=kLR, G=GU[t], Gbar=Gb, sigma=sig, kband=kb, shape=sh)


def run(w):
    res = {}
    for t in ORIG: res[t] = forecast(t, w, res)
    return res


W_GRID = [0.4, 0.6, 0.8, 0.9]
runs = {w: run(w) for w in W_GRID}
RES, WSEL = {}, {}
for t in ORIG:                                              # uyarlanır persistence: yalnız t'ye kadar gerçekleşen hatalar
    best, bw = None, 0.6
    for w, r in runs.items():
        e = [abs(r[s][0][j]["w"] - USD[j]) for s in ORIG if s < t for j in r[s][0] if j <= t and j - s <= 12]
        if len(e) >= 30:
            m = st.mean(e)
            if best is None or m < best: best, bw = m, w
    WSEL[t] = bw; RES[t] = runs[bw][t]


def naive(kind, t, j):
    if kind == "last": return USD[t]
    if kind == "yoy":
        k = j - 12
        while k > t: k -= 12
        return USD[k]
    return st.mean(USD[t - 11:t + 1])


def evaluate():
    out = {}
    for a, b, l in BUCK + [(1, 24, "Tümü")]:
        rows = [(t, j, RES[t][0][j]) for t in ORIG for j in RES[t][0] if j <= LAST and a <= j - t <= b]
        if not rows: continue
        e = [v["w"] - USD[j] for t, j, v in rows]
        out[l] = dict(n=len(rows), mae=st.mean(abs(x) for x in e), bias=st.mean(e),
                      mape=st.mean(abs(v["w"] / USD[j] - 1) for t, j, v in rows),
                      cov=st.mean(1 if v["lo"] <= USD[j] <= v["hi"] else 0 for t, j, v in rows),
                      dir=st.mean(1 if (v["w"] - USD[t]) * (USD[j] - USD[t]) > 0 else 0 for t, j, v in rows),
                      **{"nv_" + k: st.mean(abs(naive(k, t, j) - USD[j]) for t, j, v in rows) for k in ("last", "yoy", "avg12")})
    return out


if __name__ == "__main__":
    ev = evaluate()
    for l, v in ev.items():
        nb = min(v["nv_last"], v["nv_yoy"], v["nv_avg12"])
        print(f"{l:9s} n={v['n']:4d} MAE={v['mae']:6.1f} bias={v['bias']:+6.1f} MAPE={v['mape']:.2f} cov={v['cov']:.2f} dir={v['dir']:.2f} | naive-best={nb:6.1f} last={v['nv_last']:.1f} yoy={v['nv_yoy']:.1f} avg={v['nv_avg12']:.1f}")
    t = LAST; fc, inf = RES[t]
    print("w_sel", WSEL[t], {k: round(v, 2) for k, v in inf.items() if k != "shape"})
    for j in list(fc)[:14]: print(key(j), {k: round(v, 1) for k, v in fc[j].items() if k != "sig_h"})
