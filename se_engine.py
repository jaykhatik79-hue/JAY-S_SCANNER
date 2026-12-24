def _scan_monthly(df, p):
    n = len(df)
    if n < 4:
        return []
    O, H, L, C = df["Open"].values, df["High"].values, df["Low"].values, df["Close"].values
    now_ts = pd.Timestamp.now(tz="Asia/Kolkata")
    last_ts = pd.to_datetime(df.index[-1])
    is_live = (last_ts.year == now_ts.year and last_ts.month == now_ts.month)
    closed_end = n - 1 if is_live else n

    maxT = 999 if p["zStat"] == "All Unbroken" else (1 if p["zStat"] == "Fresh + 1 Touch" else 0)
    isBase, is1, isL2, isRelBase, rev = [False]*n, [False]*n, [False]*n, [False]*n, [False]*n
    bd_g_arr, bMove_arr = [0.0]*n, [0.0]*n

    for i in range(n):
        o0, h0, l0, c0, pc = O[i], H[i], L[i], C[i], (C[i-1] if i > 0 else C[i])
        bd, rg = abs(c0 - o0), h0 - l0
        gap = (max(0.0, o0 - pc) if c0 > o0 else max(0.0, pc - o0)) if i > 0 else 0.0
        bMove = (bd / o0) * 100.0 if o0 > 0 else 100.0
        bMove_arr[i] = bMove
        isBase[i] = rg > 0 and (bMove <= p["maxBaseBodyPct"] or (bd / rg <= 0.50))
        bd_g_arr[i] = (bd + gap) if p["useGaps"] else bd
        canLO = (not isBase[i]) and rg > 0 and (bd / rg > 0.50) and (bMove > p["maxBaseBodyPct"])
        is1[i] = canLO and (bMove > p["minLoPct"])
        isL2[i] = canLO
        isRelBase[i] = i > 0 and (H[i-1] - L[i-1]) > 0 and bMove_arr[i-1] <= 15.0 and is1[i] and (bMove >= bMove_arr[i-1] * 3.0)
        rev[i] = i > 0 and (isBase[i] or isRelBase[i]) and ((c0 < o0 and C[i-1] > O[i-1]) or (c0 > o0 and C[i-1] < O[i-1])) and bd >= abs(C[i-1] - O[i-1])

    zones = []
    for i in range(closed_end):
        o0, h0, l0, c0 = O[i], H[i], L[i], C[i]
        sdir = i > 1 and ((c0 > o0 and C[i-1] > O[i-1]) or (c0 < o0 and C[i-1] < O[i-1]))
        lo = 2 if (i > 2 and isL2[i] and isL2[i-1] and isBase[i-2] and sdir and not isRelBase[i]) else (1 if (is1[i] and i > 0 and (isBase[i-1] or isRelBase[i] or rev[i])) else 0)
        loBd = bd_g_arr[i] if lo == 1 else (bd_g_arr[i] + abs(C[i-1] - O[i-1]))

        for j in range(len(zones) - 1, -1, -1):
            z = zones[j]
            d, tp, bt, tc, fl = z["d"], z["tp"], z["bt"], z["tc"], z["fl"]
            hit = (d == 1 and h0 >= bt * (1.0 + p["tstMovePct"] / 100.0)) or (d == -1 and l0 <= tp * (1.0 - p["tstMovePct"] / 100.0))
            if (d == 1 and l0 <= tp and l0 >= bt) or (d == -1 and h0 >= bt and h0 <= tp):
                fl = True
                if (d == 1 and c0 > o0 and hit) or (d == -1 and c0 < o0 and hit):
                    tc += 1
                    fl = False
            elif fl and hit:
                tc += 1
                fl = False
            z["tc"], z["fl"] = tc, fl
            if (d == 1 and (c0 < bt or l0 < bt * 0.985)) or (d == -1 and (c0 > tp or h0 > tp * 1.015)) or tc > maxT:
                zones.pop(j)

        if lo > 0 and i > 3:
            bc = 0
            for k in range(p["maxBase"]):
                idx = i - lo - k
                if idx >= 0 and (isBase[idx] or (k == 0 and lo == 1 and (isRelBase[i] or rev[i]))):
                    bc += 1
                else:
                    break
            li = i - lo - bc
            liMove = ((abs(C[li] - O[li]) / O[li]) * 100.0) if (li >= 0 and O[li] > 0) else 0.0
            okLI = (not p["reqLI"]) or (li >= 0 and (H[li] - L[li]) > 0 and abs(C[li] - O[li]) / (H[li] - L[li]) >= p["liMinB"] and liMove > 5.0)
            if bc >= 1 and okLI:
                q = i - lo
                aH = max(H[q - k] for k in range(bc))
                aL = min(L[q - k] for k in range(bc))
                bBH = max(max(O[q - k], C[q - k]) for k in range(bc))
                bBL = min(min(O[q - k], C[q - k]) for k in range(bc))
                d = 1 if c0 > o0 else -1
                useLast = (bc > 3) or (bc >= 3 and ((aH - aL) > loBd * 1.2))
                pH = H[q] if useLast else aH
                pL = L[q] if useLast else aL
                pBH = max(O[q], C[q]) if useLast else bBH
                pBL = min(O[q], C[q]) if useLast else bBL
                wtw = p["zBound"] == "Wick to Wick" or (p["zBound"] == "Auto" and ((pH - pBH > (pBH - pBL) * 1.15) if d == 1 else (pBL - pL > (pBH - pBL) * 1.15)))
                zTp = (pH if wtw else pBH) if d == 1 else (max(aH, max(h0, H[i-1]) if lo == 2 else h0) if p["expMark"] else aH)
                zBt = (min(aL, min(l0, L[i-1]) if lo == 2 else l0) if p["expMark"] else aL) if d == 1 else (pL if wtw else pBL)
                zRange = zTp - zBt
                effMin = 0.85 if (bc <= 2 and (aH - aL) > loBd * 1.3) else p["minLoBase"]
                if zRange > 0 and loBd >= zRange * effMin:
                    itc = 1 if (lo == 2 and ((d == 1 and l0 <= zTp and l0 >= zBt) or (d == -1 and h0 >= zBt and h0 <= zTp))) else 0
                    if itc <= maxT:
                        loRef = min(O[q], C[q]) if d == 1 else max(O[q], C[q])
                        lo_pct = round((loBd / loRef) * 100.0, 2) if loRef > 0 else 0.0
                        zones.insert(0, {"d": d, "tp": zTp, "bt": zBt, "en": i - (lo - 1), "tc": itc, "fl": (itc > 0), "lo_pct": lo_pct})

    zones = _apply_overlap_tested(zones, maxT)
    return _finalize_zones(zones, float(C[-1]), p)
def _scan_monthly(df, p):
    n = len(df)
    if n < 4:
        return []
    O, H, L, C = df["Open"].values, df["High"].values, df["Low"].values, df["Close"].values
    now_ts = pd.Timestamp.now(tz="Asia/Kolkata")
    last_ts = pd.to_datetime(df.index[-1])
    is_live = (last_ts.year == now_ts.year and last_ts.month == now_ts.month)
    closed_end = n - 1 if is_live else n

    maxT = 999 if p["zStat"] == "All Unbroken" else (1 if p["zStat"] == "Fresh + 1 Touch" else 0)
    isBase, is1, isL2, isRelBase, rev = [False]*n, [False]*n, [False]*n, [False]*n, [False]*n
    bd_g_arr, bMove_arr = [0.0]*n, [0.0]*n

    for i in range(n):
        o0, h0, l0, c0, pc = O[i], H[i], L[i], C[i], (C[i-1] if i > 0 else C[i])
        bd, rg = abs(c0 - o0), h0 - l0
        gap = (max(0.0, o0 - pc) if c0 > o0 else max(0.0, pc - o0)) if i > 0 else 0.0
        bMove = (bd / o0) * 100.0 if o0 > 0 else 100.0
        bMove_arr[i] = bMove
        isBase[i] = rg > 0 and (bMove <= p["maxBaseBodyPct"] or (bd / rg <= 0.50))
        bd_g_arr[i] = (bd + gap) if p["useGaps"] else bd
        canLO = (not isBase[i]) and rg > 0 and (bd / rg > 0.50) and (bMove > p["maxBaseBodyPct"])
        is1[i] = canLO and (bMove > p["minLoPct"])
        isL2[i] = canLO
        isRelBase[i] = i > 0 and (H[i-1] - L[i-1]) > 0 and bMove_arr[i-1] <= 15.0 and is1[i] and (bMove >= bMove_arr[i-1] * 3.0)
        rev[i] = i > 0 and (isBase[i] or isRelBase[i]) and ((c0 < o0 and C[i-1] > O[i-1]) or (c0 > o0 and C[i-1] < O[i-1])) and bd >= abs(C[i-1] - O[i-1])

    zones = []
    for i in range(closed_end):
        o0, h0, l0, c0 = O[i], H[i], L[i], C[i]
        sdir = i > 1 and ((c0 > o0 and C[i-1] > O[i-1]) or (c0 < o0 and C[i-1] < O[i-1]))
        lo = 2 if (i > 2 and isL2[i] and isL2[i-1] and isBase[i-2] and sdir and not isRelBase[i]) else (1 if (is1[i] and i > 0 and (isBase[i-1] or isRelBase[i] or rev[i])) else 0)
        loBd = bd_g_arr[i] if lo == 1 else (bd_g_arr[i] + abs(C[i-1] - O[i-1]))

        for j in range(len(zones) - 1, -1, -1):
            z = zones[j]
            d, tp, bt, tc, fl = z["d"], z["tp"], z["bt"], z["tc"], z["fl"]
            hit = (d == 1 and h0 >= bt * (1.0 + p["tstMovePct"] / 100.0)) or (d == -1 and l0 <= tp * (1.0 - p["tstMovePct"] / 100.0))
            if (d == 1 and l0 <= tp and l0 >= bt) or (d == -1 and h0 >= bt and h0 <= tp):
                fl = True
                if (d == 1 and c0 > o0 and hit) or (d == -1 and c0 < o0 and hit):
                    tc += 1
                    fl = False
            elif fl and hit:
                tc += 1
                fl = False
            z["tc"], z["fl"] = tc, fl
            if (d == 1 and (c0 < bt or l0 < bt * 0.985)) or (d == -1 and (c0 > tp or h0 > tp * 1.015)) or tc > maxT:
                zones.pop(j)

        if lo > 0 and i > 3:
            bc = 0
            for k in range(p["maxBase"]):
                idx = i - lo - k
                if idx >= 0 and (isBase[idx] or (k == 0 and lo == 1 and (isRelBase[i] or rev[i]))):
                    bc += 1
                else:
                    break
            li = i - lo - bc
            liMove = ((abs(C[li] - O[li]) / O[li]) * 100.0) if (li >= 0 and O[li] > 0) else 0.0
            okLI = (not p["reqLI"]) or (li >= 0 and (H[li] - L[li]) > 0 and abs(C[li] - O[li]) / (H[li] - L[li]) >= p["liMinB"] and liMove > 5.0)
            if bc >= 1 and okLI:
                q = i - lo
                aH = max(H[q - k] for k in range(bc))
                aL = min(L[q - k] for k in range(bc))
                bBH = max(max(O[q - k], C[q - k]) for k in range(bc))
                bBL = min(min(O[q - k], C[q - k]) for k in range(bc))
                d = 1 if c0 > o0 else -1
                useLast = (bc > 3) or (bc >= 3 and ((aH - aL) > loBd * 1.2))
                pH = H[q] if useLast else aH
                pL = L[q] if useLast else aL
                pBH = max(O[q], C[q]) if useLast else bBH
                pBL = min(O[q], C[q]) if useLast else bBL
                wtw = p["zBound"] == "Wick to Wick" or (p["zBound"] == "Auto" and ((pH - pBH > (pBH - pBL) * 1.15) if d == 1 else (pBL - pL > (pBH - pBL) * 1.15)))
                zTp = (pH if wtw else pBH) if d == 1 else (max(aH, max(h0, H[i-1]) if lo == 2 else h0) if p["expMark"] else aH)
                zBt = (min(aL, min(l0, L[i-1]) if lo == 2 else l0) if p["expMark"] else aL) if d == 1 else (pL if wtw else pBL)
                zRange = zTp - zBt
                effMin = 0.85 if (bc <= 2 and (aH - aL) > loBd * 1.3) else p["minLoBase"]
                if zRange > 0 and loBd >= zRange * effMin:
                    itc = 1 if (lo == 2 and ((d == 1 and l0 <= zTp and l0 >= zBt) or (d == -1 and h0 >= zBt and h0 <= zTp))) else 0
                    if itc <= maxT:
                        loRef = min(O[q], C[q]) if d == 1 else max(O[q], C[q])
                        lo_pct = round((loBd / loRef) * 100.0, 2) if loRef > 0 else 0.0
                        zones.insert(0, {"d": d, "tp": zTp, "bt": zBt, "en": i - (lo - 1), "tc": itc, "fl": (itc > 0), "lo_pct": lo_pct})

    zones = _apply_overlap_tested(zones, maxT)
    return _finalize_zones(zones, float(C[-1]), p)
def scan_pine(df_raw, p):
    idx = pd.to_datetime(df_raw.index)
    if p["tf"] == "1D":
        grp = idx.date
    elif p["tf"] == "1W":
        grp = idx.to_period("W-SUN")
    elif p["tf"] == "1M":
        grp = idx.year * 12 + idx.month
    elif p["tf"] == "3M":
        grp = idx.year * 4 + (idx.month - 1) // 3
    elif p["tf"] == "6M":
        grp = idx.year * 2 + (idx.month - 1) // 6
    else:
        grp = idx.year

    df = df_raw.groupby(grp, sort=True).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    if p["tf"] == "1M":
        return _scan_monthly(df, p)

    n = len(df)
    if n < 4:
        return []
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
            loBd = bd_g if lo == 1 else bd_g + abs(C[i-1] - O[i-1])
            loRg = eff if lo == 1 else eff + (H[i-1] - L[i-1])
            loRef = (min(min(o0, c0), pc) if (p["useGaps"] and i > 0) else min(o0, c0)) if lo == 1 else min(min(o0, c0), min(O[i-1], C[i-1]))
            lo_pct = round((loBd / loRef) * 100.0, 2) if loRef > 0 else 0.0
            if loRg <= 0 or loBd / loRg * 100.0 < p["loBodyPct"] or loRef <= 0 or lo_pct < p["minLoPct"]:
                lo = 0

        for j in range(len(zones) - 1, -1, -1):
            z = zones[j]
            if i > z["en"]:
                d, tc, tp, bt, fl = z["d"], z["tc"], z["tp"], z["bt"], z["fl"]
                hit = (d == 1 and h0 >= bt * (1.0 + p["tstMovePct"] / 100.0)) or (d == -1 and l0 <= tp * (1.0 - p["tstMovePct"] / 100.0))
                if (d == 1 and l0 <= tp and l0 >= bt) or (d == -1 and h0 >= bt and h0 <= tp):
                    fl = True
                    if (d == 1 and c0 > o0 and hit) or (d == -1 and c0 < o0 and hit):
                        tc += 1
                        fl = False
                elif fl and hit:
                    tc += 1
                    fl = False
                z["tc"], z["fl"] = tc, fl
                if (d == 1 and l0 < bt) or (d == -1 and h0 > tp) or tc > maxT:
                    zones.pop(j)

        if lo > 0 and i > 3 and i < n - 1:
            bc = sum(1 for k in range(p["maxBase"]) if i - lo - k >= 0 and (B[i - lo - k] or (k == 0 and lo == 1 and rev)))
            li = i - lo - bc
            okLI = (not p["reqLI"]) or (li >= 0 and (H[li] - L[li]) > 0 and abs(C[li] - O[li]) / (H[li] - L[li]) >= p["liMinB"] and (H[li] - L[li]) >= atr * p["liMinA"])
            if bc >= 1 and okLI:
                q = i - lo
                aH, aL = max(H[q - k] for k in range(bc)), min(L[q - k] for k in range(bc))
                if c0 > o0 and q - bc >= 0 and H[q - bc] > L[q - bc] and abs(C[q - bc] - O[q - bc]) / (H[q - bc] - L[q - bc]) <= p["bMaxB"]:
                    aL = min(aL, L[q - bc])
                if (eff if lo == 1 else m2) >= abs(C[q] - O[q]) * p["minLoBase"]:
                    d, bH, bL, bBH, bBL = (1 if c0 > o0 else -1), H[q], L[q], max(O[q], C[q]), min(O[q], C[q])
                    wtw = p["zBound"] == "Wick to Wick" or (p["zBound"] == "Auto" and ((bH - bBH > (bBH - bBL) * 1.15) if d == 1 else (bBL - bL > (bBH - bBL) * 1.15)))
                    zTp = (bH if wtw else bBH) if d == 1 else (max(aH, max(h0, H[i-1]) if lo == 2 else h0) if p["expMark"] else bH)
                    zBt = (min(aL, min(l0, L[i-1]) if lo == 2 else l0) if p["expMark"] else aL) if d == 1 else (bL if wtw else bBL)
                    itc = 1 if (lo == 2 and ((d == 1 and l0 <= zTp and l0 >= zBt) or (d == -1 and h0 >= zBt and h0 <= zTp))) else 0
                    if itc <= maxT:
                        zones.insert(0, {"d": d, "tp": zTp, "bt": zBt, "en": i - (lo - 1), "tc": itc, "fl": (itc > 0), "lo_pct": lo_pct})

    zones = _apply_overlap_tested(zones, maxT)
    return _finalize_zones(zones, float(C[-1]), p)
