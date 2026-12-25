import pandas as pd, re, importlib

TFS = ["1D", "1W", "1M", "3M", "6M", "1Y"]
MODS = {"1D": "se_1d", "1W": "se_1w", "1M": "se_1m", "3M": "se_3m", "6M": "se_6m", "1Y": "se_1y"}

def get_shared_codes():
    out = {}
    for tf, mod_nm in MODS.items():
        try:
            out[tf] = getattr(importlib.reload(importlib.import_module(mod_nm)), "CODE", "").strip()
        except Exception:
            out[tf] = ""
    return out

def parse_pine(code, tf):
    p = {"tf": tf, "zBound": "Body to Wick", "expMark": True, "maxBase": 4, "bMaxB": 0.65, "maxBaseBodyPct": 13.0, "bMaxATR": 1.15, "loMinB": 0.45, "loBodyPct": 40.0, "lo2MinB": 0.35, "l1ATR": 0.85, "l2ATR": 1.15, "minLoPct": 10.0, "minLoBase": 2.0, "reqLI": True, "liMinB": 0.35, "liMinA": 0.35, "useGaps": True, "tstMovePct": 15.0, "zStat": "Only Fresh", "maxDem": 3, "maxSup": 3}
    for k in p:
        if k == "reqLI":
            continue
        m = re.search(rf'\b{k}\s*=\s*input(?:\.\w+)?\(\s*("[^"]+"|true|false|-?\d+(?:\.\d+)?)', code, re.I)
        if m:
            v = m.group(1).strip('"')
            p[k] = (v.lower() == "true") if isinstance(p[k], bool) else (int(float(v)) if isinstance(p[k], int) else (float(v) if isinstance(p[k], float) else v))
    p["reqLI"] = True
    return p

def _update_zone_lifecycle(zones, h0, l0, c0, o0, tst_pct, maxT, strict_brk=False):
    for j in range(len(zones) - 1, -1, -1):
        z = zones[j]
        d, tc, tp, bt, fl = z["d"], z["tc"], z["tp"], z["bt"], z["fl"]
        zr = abs(tp - bt)
        touched = bool(z.get("touched", False) or fl or tc > 0)
        max_mv = float(z.get("max_mv", 0.0))

        if (d == 1 and l0 <= tp and l0 >= bt) or (d == -1 and h0 >= bt and h0 <= tp):
            touched = True
            fl = True

        if touched:
            cur_mv = max(0.0, h0 - tp) if d == 1 else max(0.0, bt - l0)
            if cur_mv > max_mv:
                max_mv = cur_mv

        hit = (d == 1 and h0 >= bt * (1.0 + tst_pct / 100.0)) or (d == -1 and l0 <= tp * (1.0 - tst_pct / 100.0))
        if touched and fl and hit:
            tc += 1
            fl = False

        z["tc"], z["fl"], z["touched"], z["max_mv"] = tc, fl, touched, max_mv

        brk = (d == 1 and (c0 < bt or l0 < bt * 0.985)) or (d == -1 and (c0 > tp or h0 > tp * 1.015)) if strict_brk else ((d == 1 and l0 < bt) or (d == -1 and h0 > tp))
        done_1x = (touched and zr > 0 and max_mv >= 1.0 * zr)
        if brk or done_1x or tc > maxT:
            zones.pop(j)

def _apply_overlap_tested(zones, maxT):
    kept = []
    for z in reversed(zones):
        tp, bt, d = z["tp"], z["bt"], z["d"]
        if any(oz["d"] == d and (min(tp, oz["tp"]) - max(bt, oz["bt"])) > 0 and min(tp - bt, oz["tp"] - oz["bt"]) > 0 and ((min(tp, oz["tp"]) - max(bt, oz["bt"])) / min(tp - bt, oz["tp"] - oz["bt"])) > 0.98 for oz in kept):
            z["tc"], z["fl"], z["touched"] = max(1, int(z.get("tc", 0))), True, True
            if z["tc"] > maxT: continue
        kept.append(z)
    return list(reversed(kept))

def _finalize_zones(zones, cmp, p):
    out, dc, sc = [], 0, 0
    for z in zones:
        tp, bt, d = z["tp"], z["bt"], z["d"]
        zr = abs(tp - bt)
        in_z = (bt <= cmp <= tp)
        touched = bool(z.get("touched", False) or z.get("fl") or z.get("tc", 0) > 0 or in_z)
        max_mv = float(z.get("max_mv", 0.0))
        if touched and zr > 0:
            cur_mv = max(0.0, cmp - tp) if d == 1 else max(0.0, bt - cmp)
            max_mv = max(max_mv, cur_mv)

        if touched and zr > 0 and max_mv >= 1.0 * zr:
            continue

        z["status"] = "🔥 In Zone" if touched else "🟢 Fresh"

        if d == 1 and dc < p["maxDem"]: dc += 1; out.append(z)
        elif d == -1 and sc < p["maxSup"]: sc += 1; out.append(z)
    return out
def _scan_monthly(df, p):
    n = len(df)
    if n < 4: return []
    O, H, L, C = df["Open"].values, df["High"].values, df["Low"].values, df["Close"].values
    now_ts, last_ts = pd.Timestamp.now(tz="Asia/Kolkata"), pd.to_datetime(df.index[-1])
    closed_end = n - 1 if (last_ts.year == now_ts.year and last_ts.month == now_ts.month) else n
    maxT = 999 if p["zStat"] == "All Unbroken" else (1 if p["zStat"] == "Fresh + 1 Touch" else 0)
    isBase, is1, isL2, isRelBase, rev = [False]*n, [False]*n, [False]*n, [False]*n, [False]*n
    bd_g, bMove = [0.0]*n, [0.0]*n
    for i in range(n):
        o0, h0, l0, c0, pc = O[i], H[i], L[i], C[i], (C[i-1] if i > 0 else C[i])
        bd, rg = abs(c0 - o0), h0 - l0
        gap = (max(0.0, o0 - pc) if c0 > o0 else max(0.0, pc - o0)) if i > 0 else 0.0
        bMove[i] = (bd / o0) * 100.0 if o0 > 0 else 100.0
        isBase[i] = rg > 0 and (bMove[i] <= p["maxBaseBodyPct"] or (bd / rg <= 0.50))
        bd_g[i] = (bd + gap) if p["useGaps"] else bd
        canLO = (not isBase[i]) and rg > 0 and (bd / rg > 0.50) and (bMove[i] > p["maxBaseBodyPct"])
        is1[i], isL2[i] = canLO and (bMove[i] > p["minLoPct"]), canLO
        isRelBase[i] = i > 0 and (H[i-1] - L[i-1]) > 0 and bMove[i-1] <= 15.0 and is1[i] and (bMove[i] >= bMove[i-1] * 3.0)
        rev[i] = i > 0 and (isBase[i] or isRelBase[i]) and ((c0 < o0 and C[i-1] > O[i-1]) or (c0 > o0 and C[i-1] < O[i-1])) and bd >= abs(C[i-1] - O[i-1])
    zones = []
    for i in range(n):
        o0, h0, l0, c0 = O[i], H[i], L[i], C[i]
        _update_zone_lifecycle(zones, h0, l0, c0, o0, p["tstMovePct"], maxT, strict_brk=True)
        if i >= closed_end:
            continue
        sdir = i > 1 and ((c0 > o0 and C[i-1] > O[i-1]) or (c0 < o0 and C[i-1] < O[i-1]))
        lo = 2 if (i > 2 and isL2[i] and isL2[i-1] and isBase[i-2] and sdir and not isRelBase[i]) else (1 if (is1[i] and i > 0 and (isBase[i-1] or isRelBase[i] or rev[i])) else 0)
        loBd = bd_g[i] if lo == 1 else (bd_g[i] + abs(C[i-1] - O[i-1]))
        if lo > 0 and i > 3:
            bc = 0
            for k in range(p["maxBase"]):
                idx = i - lo - k
                if idx >= 0 and (isBase[idx] or (k == 0 and lo == 1 and (isRelBase[i] or rev[i]))): bc += 1
                else: break
            li = i - lo - bc
            liMove = ((abs(C[li] - O[li]) / O[li]) * 100.0) if (li >= 0 and O[li] > 0) else 0.0
            okLI = (not p["reqLI"]) or (li >= 0 and (H[li] - L[li]) > 0 and abs(C[li] - O[li]) / (H[li] - L[li]) >= p["liMinB"] and liMove > 5.0)
            if bc >= 1 and okLI:
                q = i - lo
                aH, aL = max(H[q - k] for k in range(bc)), min(L[q - k] for k in range(bc))
                bBH, bBL = max(max(O[q - k], C[q - k]) for k in range(bc)), min(min(O[q - k], C[q - k]) for k in range(bc))
                d = 1 if c0 > o0 else -1
                useLast = (bc > 3) or (bc >= 3 and ((aH - aL) > loBd * 1.2))
                pH, pL, pBH, pBL = (H[q], L[q], max(O[q], C[q]), min(O[q], C[q])) if useLast else (aH, aL, bBH, bBL)
                wtw = p["zBound"] == "Wick to Wick" or (p["zBound"] == "Auto" and ((pH - pBH > (pBH - pBL) * 1.15) if d == 1 else (pBL - pL > (pBH - pBL) * 1.15)))
                zTp = (pH if wtw else pBH) if d == 1 else (max(aH, max(h0, H[i-1]) if lo == 2 else h0) if p["expMark"] else aH)
                zBt = (min(aL, min(l0, L[i-1]) if lo == 2 else l0) if p["expMark"] else aL) if d == 1 else (pL if wtw else pBL)
                zRange, effMin = zTp - zBt, (0.85 if (bc <= 2 and (aH - aL) > loBd * 1.3) else p["minLoBase"])
                if zRange > 0 and loBd >= zRange * effMin:
                    itc = 1 if (lo == 2 and ((d == 1 and l0 <= zTp and l0 >= zBt) or (d == -1 and h0 >= zBt and h0 <= zTp))) else 0
                    if itc <= maxT:
                        loRef = min(O[q], C[q]) if d == 1 else max(O[q], C[q])
                        zones.insert(0, {"d": d, "tp": zTp, "bt": zBt, "en": i - (lo - 1), "tc": itc, "fl": (itc > 0), "touched": (itc > 0), "max_mv": 0.0, "lo_pct": round((loBd / loRef) * 100.0, 2) if loRef > 0 else 0.0})
    return _finalize_zones(_apply_overlap_tested(zones, maxT), float(C[-1]), p)
def scan_pine(df_raw, p):
    idx = pd.to_datetime(df_raw.index)
    grp = idx.date if p["tf"] == "1D" else (idx.to_period("W-SUN") if p["tf"] == "1W" else (idx.year * 12 + idx.month if p["tf"] == "1M" else (idx.year * 4 + (idx.month - 1) // 3 if p["tf"] == "3M" else (idx.year * 2 + (idx.month - 1) // 6 if p["tf"] == "6M" else idx.year))))
    df = df_raw.groupby(grp, sort=True).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    if p["tf"] == "1M": return _scan_monthly(df, p)
    n = len(df)
    if n < 4: return []
    O, H, L, C = df["Open"].values, df["High"].values, df["Low"].values, df["Close"].values
    maxT = 999 if p["zStat"] == "All Unbroken" else (1 if p["zStat"] == "Fresh + 1 Touch" else 0)
    B, L2, zones, atr = [False]*n, [False]*n, [], 0.0
    for i in range(n):
        o0, h0, l0, c0, pc = O[i], H[i], L[i], C[i], (C[i-1] if i > 0 else C[i])
        tr = (h0 - l0) if i == 0 else max(h0 - l0, abs(h0 - pc), abs(l0 - pc))
        atr = tr if i == 0 else ((atr * i + tr) / (i + 1) if i < 14 else (atr * 13.0 + tr) / 14.0)
        bd, rg = abs(c0 - o0), h0 - l0
        gap = (max(0.0, o0 - pc) if c0 > o0 else max(0.0, pc - o0)) if i > 0 else 0.0
        eff = max(rg, h0 - pc, pc - l0) if (p["useGaps"] and i > 0) else rg
        bMove = (bd / min(o0, c0)) * 100.0 if min(o0, c0) > 0 else 100.0
        smallB = bMove < p["maxBaseBodyPct"] or (bMove > 15.0 and rg > 0 and bd / rg <= 0.35)
        B[i] = rg > 0 and smallB and bd / rg <= p["bMaxB"] and (rg <= atr * (p["bMaxATR"] + 0.2) or (i + 1 < n and (C[i+1] < O[i+1] or bd / rg <= 0.50)))
        bd_g = (bd + gap) if p["useGaps"] else bd
        is1 = eff > 0 and bd_g / eff >= p["loMinB"] and eff >= atr * p["l1ATR"]
        L2[i] = eff > 0 and bd_g / eff >= p["lo2MinB"] and eff >= atr * 0.5
        rev = i > 0 and smallB and ((c0 < o0 and C[i-1] > O[i-1]) or (c0 > o0 and C[i-1] < O[i-1])) and bd >= abs(C[i-1] - O[i-1])
        m2 = (max(max(h0, H[i-1]) - min(l0, L[i-1]), max(h0 - C[i-2], C[i-2] - l0)) if p["useGaps"] else max(h0, H[i-1]) - min(l0, L[i-1])) if i > 2 else 0.0
        sdir = i > 1 and ((c0 > o0 and C[i-1] > O[i-1]) or (c0 < o0 and C[i-1] < O[i-1]))
        lo = 1 if (is1 and i > 0 and (B[i-1] or rev)) else (2 if (i > 2 and L2[i] and L2[i-1] and B[i-2] and sdir and m2 >= atr * p["l2ATR"]) else 0)
        lo_pct = 0.0
        if lo > 0:
            loBd, loRg = (bd_g if lo == 1 else bd_g + abs(C[i-1] - O[i-1])), (eff if lo == 1 else eff + (H[i-1] - L[i-1]))
            loRef = (min(min(o0, c0), pc) if (p["useGaps"] and i > 0) else min(o0, c0)) if lo == 1 else min(min(o0, c0), min(O[i-1], C[i-1]))
            lo_pct = round((loBd / loRef) * 100.0, 2) if loRef > 0 else 0.0
            if loRg <= 0 or loBd / loRg * 100.0 < p["loBodyPct"] or loRef <= 0 or lo_pct < p["minLoPct"]: lo = 0
        active_prev = [z for z in zones if i > z["en"]]
        keep_new = [z for z in zones if i <= z["en"]]
        _update_zone_lifecycle(active_prev, h0, l0, c0, o0, p["tstMovePct"], maxT, strict_brk=False)
        zones = active_prev + keep_new
        if lo > 0 and i > 3 and i < n - 1:
            bc = sum(1 for k in range(p["maxBase"]) if i - lo - k >= 0 and (B[i - lo - k] or (k == 0 and lo == 1 and rev)))
            li = i - lo - bc
            okLI = (not p["reqLI"]) or (li >= 0 and (H[li] - L[li]) > 0 and abs(C[li] - O[li]) / (H[li] - L[li]) >= p["liMinB"] and (H[li] - L[li]) >= atr * p["liMinA"])
            if bc >= 1 and okLI:
                q = i - lo
                aH, aL = max(H[q - k] for k in range(bc)), min(L[q - k] for k in range(bc))
                if c0 > o0 and q - bc >= 0 and H[q - bc] > L[q - bc] and abs(C[q - bc] - O[q - bc]) / (H[q - bc] - L[q - bc]) <= p["bMaxB"]: aL = min(aL, L[q - bc])
                if (eff if lo == 1 else m2) >= abs(C[q] - O[q]) * p["minLoBase"]:
                    d, bH, bL, bBH, bBL = (1 if c0 > o0 else -1), H[q], L[q], max(O[q], C[q]), min(O[q], C[q])
                    wtw = p["zBound"] == "Wick to Wick" or (p["zBound"] == "Auto" and ((bH - bBH > (bBH - bBL) * 1.15) if d == 1 else (bBL - bL > (bBH - bBL) * 1.15)))
                    zTp = (bH if wtw else bBH) if d == 1 else (max(aH, max(h0, H[i-1]) if lo == 2 else h0) if p["expMark"] else bH)
                    zBt = (min(aL, min(l0, L[i-1]) if lo == 2 else l0) if p["expMark"] else aL) if d == 1 else (bL if wtw else bBL)
                    itc = 1 if (lo == 2 and ((d == 1 and l0 <= zTp and l0 >= zBt) or (d == -1 and h0 >= zBt and h0 <= zTp))) else 0
                    if itc <= maxT: zones.insert(0, {"d": d, "tp": zTp, "bt": zBt, "en": i - (lo - 1), "tc": itc, "fl": (itc > 0), "touched": (itc > 0), "max_mv": 0.0, "lo_pct": lo_pct})
    return _finalize_zones(_apply_overlap_tested(zones, maxT), float(C[-1]), p)
