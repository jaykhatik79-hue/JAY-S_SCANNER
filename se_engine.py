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
    p = {
        "tf": tf, "zBound": "Body to Wick", "expMark": True, "maxBase": 4, "bMaxB": 0.65,
        "maxBaseBodyPct": 13.0, "bMaxATR": 1.15, "loMinB": 0.45, "loBodyPct": 40.0,
        "lo2MinB": 0.35, "l1ATR": 0.85, "l2ATR": 1.15, "minLoPct": 10.0, "minLoBase": 2.0,
        "reqLI": True, "liMinB": 0.35, "liMinA": 0.35, "useGaps": True, "tstMovePct": 15.0,
        "zStat": "Only Fresh", "maxDem": 3, "maxSup": 3,
        "i_side": "Both", "i_zFilt": "All Unbroken", "i_maxD": 10, "i_maxS": 10, "i_lb": 104,
        "i_maxBC": 5, "i_maxBB": 4.5, "i_w2wP": 3.0, "i_minLC": 1, "i_maxLC": 3,
        "i_minLP": 5.0, "i_eachLP": 4.0, "i_minLB": 1.2, "i_prox": "Body to Wick",
        "i_exp": True, "i_maxT": 2, "i_tstP": 8.0, "i_brkM": "Wick",
        "lookDays": 365, "maxBc": 4, "maxLoC": 3, "maxBdy": 3.5, "maxGapP": 1.5,
        "minLo1P": 3.0, "minLoGapP": 3.55, "minLo2P": 2.0, "tstMvP": 4.0, "minLoBs": 1.2,
        "reqLi": True, "minLiP": 2.0, "minLiR": 0.40, "minLoR": 0.50, "proxMd": "Auto",
        "autoMaxPct": 3.0, "expMk": True, "zoneMd": "Unbroken All", "maxTch": 1,
    }
    for k in p:
        if k in ("reqLI", "reqLi"):
            continue
        m = re.search(rf'\b{k}\s*=\s*input(?:\.\w+)?\(\s*("[^"]+"|true|false|-?\d+(?:\.\d+)?)', code, re.I)
        if m:
            v = m.group(1).strip('"')
            p[k] = (v.lower() == "true") if isinstance(p[k], bool) else (int(float(v)) if isinstance(p[k], int) else (float(v) if isinstance(p[k], float) else v))
    p["reqLI"], p["reqLi"], p["maxBc"] = True, True, 4
    return p

def _update_zone_lifecycle(zones, h0, l0, c0, o0, tst_pct, maxT, strict_brk=False, close_brk=False):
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

        if close_brk:
            brk = (d == 1 and c0 < bt) or (d == -1 and c0 > tp)
        elif strict_brk:
            brk = (d == 1 and (c0 < bt or l0 < bt * 0.985)) or (d == -1 and (c0 > tp or h0 > tp * 1.015))
        else:
            brk = (d == 1 and l0 < bt) or (d == -1 and h0 > tp)
        done_1x = (touched and zr > 0 and max_mv >= 1.0 * zr)
        if brk or done_1x or tc > maxT:
            zones.pop(j)

def _apply_overlap_tested(zones, maxT):
    kept = []
    for z in reversed(zones):
        tp, bt, d = z["tp"], z["bt"], z["d"]
        if any(oz["d"] == d and (min(tp, oz["tp"]) - max(bt, oz["bt"])) > 0 and min(tp - bt, oz["tp"] - oz["bt"]) > 0 and ((min(tp, oz["tp"]) - max(bt, oz["bt"])) / min(tp - bt, oz["tp"] - oz["bt"])) > 0.98 for oz in kept):
            z["tc"], z["fl"], z["touched"] = max(1, int(z.get("tc", 0))), True, True
            if z["tc"] > maxT:
                continue
        kept.append(z)
    return list(reversed(kept))

def _finalize_zones(zones, cmp, p, max_d=None, max_s=None):
    out, dc, sc = [], 0, 0
    lim_d = p["maxDem"] if max_d is None else max_d
    lim_s = p["maxSup"] if max_s is None else max_s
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
        z.setdefault("created_dt", "")
        if d == 1 and dc < lim_d:
            dc += 1
            out.append(z)
        elif d == -1 and sc < lim_s:
            sc += 1
            out.append(z)
    return out
def _scan_daily(df, p):
    n = len(df)
    if n < 6:
        return []
    O = df["Open"].astype(float).values
    H = df["High"].astype(float).values
    L = df["Low"].astype(float).values
    C = df["Close"].astype(float).values
    idx_ts = pd.DatetimeIndex(pd.to_datetime(df.index))
    last_dt = idx_ts[-1].normalize()
    now_dt = pd.Timestamp.now().normalize()
    is_live_day = (last_dt == now_dt) and (pd.Timestamp.now().hour < 16)
    closed_end = n - 1 if is_live_day else n

    cutoff_dt = idx_ts[-1] - pd.Timedelta(days=int(p["lookDays"]))
    maxT = 0 if p["zoneMd"] == "Fresh" else (int(p["maxTch"]) if p["zoneMd"] == "Tested" else 999)
    max_bc = int(p["maxBc"])
    max_loc = int(p["maxLoC"])

    zones = []
    for i in range(n):
        o0, h0, l0, c0 = O[i], H[i], L[i], C[i]
        cur_dt = idx_ts[i]

        for j in range(len(zones) - 1, -1, -1):
            z = zones[j]
            t, tp, bt, tc, inz = z["d"], z["tp"], z["bt"], z["tc"], z["inz"]
            zr = abs(tp - bt)
            touched = bool(z.get("touched", False) or inz or tc > 0)
            max_mv = float(z.get("max_mv", 0.0))

            brk = (z["dt"] < cutoff_dt) or ((c0 < bt or l0 < bt) if t == 1 else (c0 > tp or h0 > tp))
            tch = (not brk) and ((l0 <= tp) if t == 1 else (h0 >= bt))
            if tch:
                touched = True
            if touched and not brk:
                cur_mv = max(0.0, h0 - tp) if t == 1 else max(0.0, bt - l0)
                if cur_mv > max_mv:
                    max_mv = cur_mv

            mv = (not brk) and (not tch) and inz and (((h0 - tp) / tp if tp > 0 else 0.0) if t == 1 else ((bt - l0) / bt if bt > 0 else 0.0)) * 100.0 >= float(p["tstMvP"])
            inz = True if tch else (False if mv else inz)
            tc = (1 if tc == 0 else tc) if tch else (tc + 1 if mv else tc)

            done_1x = (touched and zr > 0 and max_mv >= 1.0 * zr)
            if brk or done_1x or tc > maxT:
                zones.pop(j)
            else:
                z["tc"], z["inz"], z["fl"], z["touched"], z["max_mv"] = tc, inz, inz, touched, max_mv

        if i >= closed_end or i <= (max_bc + max_loc + 2) or cur_dt < cutoff_dt:
            continue

        for loCnt in range(1, max_loc + 1):
            allBull, allBear, allLoPctOk, anyLoRatioOk = True, True, True, False
            loHi, loLo = h0, l0
            firstLo = loCnt - 1
            valid_m = True
            for m in range(loCnt):
                mi = i - m
                if mi - 1 < 0:
                    valid_m = False
                    break
                mBd = abs(C[mi] - O[mi])
                mRng = H[mi] - L[mi]
                mRef = C[mi - 1] if C[mi - 1] > 0 else O[mi]
                mPct = (max(mBd, abs(C[mi] - C[mi - 1])) / mRef) * 100.0 if mRef > 0 else 0.0
                isOppGap = (C[mi] > O[mi] and O[mi] < C[mi - 1]) or (C[mi] < O[mi] and O[mi] > C[mi - 1])
                allBull = allBull and (C[mi] > O[mi])
                allBear = allBear and (C[mi] < O[mi])
                req_pct = (float(p["minLoGapP"]) if isOppGap else float(p["minLo1P"])) if m == firstLo else float(p["minLo2P"])
                allLoPctOk = allLoPctOk and (mPct >= req_pct)
                anyLoRatioOk = anyLoRatioOk or (mRng > 0 and (mBd / mRng) >= float(p["minLoR"]))
                loHi = max(loHi, H[mi])
                loLo = min(loLo, L[mi])

            if valid_m and (allBull or allBear) and allLoPctOk and anyLoRatioOk:
                bc, invGap = 0, False
                for k in range(loCnt, loCnt + max_bc):
                    ki = i - k
                    if ki - 1 < 0:
                        break
                    bBd = abs(C[ki] - O[ki])
                    bRng = H[ki] - L[ki]
                    bBodyPct = (bBd / O[ki]) * 100.0 if O[ki] > 0 else 0.0
                    gapPct = (abs(O[ki] - C[ki - 1]) / C[ki - 1]) * 100.0 if C[ki - 1] > 0 else 0.0
                    bChgPct = (abs(C[ki] - C[ki - 1]) / C[ki - 1]) * 100.0 if C[ki - 1] > 0 else 0.0
                    isMaruLeg = (bRng > 0) and ((bBd / bRng) >= 0.80) and (bBodyPct >= 1.0)
                    isBase = (not isMaruLeg) and (not (bc >= 1 and gapPct > float(p["maxGapP"]) and bChgPct >= float(p["minLiP"]))) and (bChgPct <= 0.80 or (bBodyPct <= float(p["maxBdy"]) and (bRng == 0 or (bBd / bRng) <= 0.50)))
                    invGap = invGap or (isBase and gapPct > float(p["maxGapP"])) or ((not isBase) and bc >= 1 and gapPct > float(p["maxGapP"]) and (not isMaruLeg))
                    if isBase:
                        bc += 1
                    if (not isBase) or (gapPct > float(p["maxGapP"])):
                        break

                if bc >= 1 and (i - (loCnt + bc - 1)) >= 0 and idx_ts[i - (loCnt + bc - 1)] >= cutoff_dt:
                    li = i - (loCnt + bc)
                    if li - 1 >= 0:
                        liBd = abs(C[li] - O[li])
                        liRng = H[li] - L[li]
                        liBodyPct = (liBd / O[li]) * 100.0 if O[li] > 0 else 0.0
                        liRef = C[li - 1] if C[li - 1] > 0 else O[li]
                        liPct = (max(liBd, abs(C[li] - C[li - 1])) / liRef) * 100.0 if liRef > 0 else 0.0
                        li_ok = (not p["reqLi"]) or invGap or (liRng > 0 and (((liBd / liRng) >= 0.80 and liBodyPct >= 1.0) or ((liBd / liRng) >= float(p["minLiR"]) and liPct >= float(p["minLiP"]))))
                        if li_ok:
                            b0 = i - loCnt
                            aH, aL = H[b0], L[b0]
                            mTp, mBt = max(O[b0], C[b0]), min(O[b0], C[b0])
                            for b in range(1, bc):
                                bi = i - (loCnt + b)
                                aH, aL = max(aH, H[bi]), min(aL, L[bi])
                                mTp, mBt = max(mTp, max(O[bi], C[bi])), min(mBt, min(O[bi], C[bi]))
                            useNearest = (bc > 3) or invGap
                            isRev = (not invGap) and ((allBull and C[li] < O[li]) or (allBear and C[li] > O[li]))
                            nH, nL = H[b0], L[b0]
                            nTp, nBt = max(O[b0], C[b0]), min(O[b0], C[b0])
                            demDist = (min(aL, min(L[li], loLo)) if isRev else min(aL, loLo)) if p["expMk"] else aL
                            supDist = (max(aH, max(H[li], loHi)) if isRev else max(aH, loHi)) if p["expMk"] else aH
                            pm = str(p["proxMd"])
                            apct = float(p["autoMaxPct"])
                            dWtw = (pm == "Wick to Wick") or (pm == "Auto" and demDist > 0 and (((nH if useNearest else aH) - demDist) / demDist * 100.0 <= apct))
                            sWtw = (pm == "Wick to Wick") or (pm == "Auto" and (nL if useNearest else aL) > 0 and ((supDist - (nL if useNearest else aL)) / (nL if useNearest else aL) * 100.0 <= apct))
                            tp = ((nH if dWtw else nTp) if useNearest else (aH if dWtw else mTp)) if allBull else supDist
                            bt = demDist if allBull else ((nL if sWtw else nBt) if useNearest else (aL if sWtw else mBt))
                            f_idx = i - firstLo
                            totMove = abs(c0 - min(O[f_idx], C[f_idx - 1])) if allBull else abs(max(O[f_idx], C[f_idx - 1]) - c0)
                            zStart = b0 if useNearest else (i - (loCnt + bc - 1))
                            altStart = i - (loCnt + bc - 1)
                            if (len(zones) == 0 or (zones[0]["zStart"] != zStart and zones[0]["zStart"] != altStart)) and tp > bt and totMove >= float(p["minLoBs"]) * (tp - bt):
                                lo_ref = min(O[f_idx], C[f_idx - 1]) if allBull else max(O[f_idx], C[f_idx - 1])
                                zones.insert(0, {
                                    "d": 1 if allBull else -1, "tp": tp, "bt": bt, "en": i,
                                    "dt": idx_ts[zStart], "zStart": zStart, "created_dt": cur_dt.strftime("%Y-%m-%d"),
                                    "tc": 0, "fl": False, "inz": False, "touched": False,
                                    "max_mv": 0.0, "lo_pct": round((totMove / lo_ref) * 100.0, 2) if lo_ref > 0 else 0.0,
                                })
                                break

    return _finalize_zones(_apply_overlap_tested(zones, maxT), float(C[-1]), p, max_d=int(p["maxDem"]), max_s=int(p["maxSup"]))
def _scan_weekly(df, p):
    n = len(df)
    if n < 6:
        return []
    O = df["Open"].astype(float).values
    H = df["High"].astype(float).values
    L = df["Low"].astype(float).values
    C = df["Close"].astype(float).values
    idx_ts = pd.DatetimeIndex(pd.to_datetime(df.index))
    last_wk_start = idx_ts[-1].normalize()
    now_naive = pd.Timestamp.now()
    cur_wk_start = (now_naive - pd.Timedelta(days=now_naive.weekday())).normalize()
    closed_end = n - 1 if last_wk_start >= cur_wk_start else n

    alT = 0 if p["i_zFilt"] == "Only Fresh (0 Touch)" else (1 if p["i_zFilt"] == "Max 1-Time Tested" else int(p["i_maxT"]))
    maxT = min(alT, int(p["i_maxT"]))
    close_brk = (str(p["i_brkM"]).lower() == "close")
    min_bar_idx = max(0, n - int(p["i_lb"]))

    atr_arr = [0.0] * n
    atr = 0.0
    for i in range(n):
        tr = (H[i] - L[i]) if i == 0 else max(H[i] - L[i], abs(H[i] - C[i - 1]), abs(L[i] - C[i - 1]))
        atr = tr if i == 0 else ((atr * i + tr) / (i + 1) if i < 14 else (atr * 13.0 + tr) / 14.0)
        atr_arr[i] = atr

    zones = []
    for i in range(n):
        o0, h0, l0, c0 = O[i], H[i], L[i], C[i]
        wA = atr_arr[i]

        for j in range(len(zones) - 1, -1, -1):
            z = zones[j]
            d, tc, tp, bt, aw, bn = z["d"], z["tc"], z["tp"], z["bt"], z["aw"], z["bn"]
            zr = abs(tp - bt)
            touched = bool(z.get("touched", False) or aw or tc > 0)
            max_mv = float(z.get("max_mv", 0.0))

            if (d == 1 and l0 <= tp and l0 >= bt) or (d == -1 and h0 >= bt and h0 <= tp):
                touched = True
            if touched:
                cur_mv = max(0.0, h0 - tp) if d == 1 else max(0.0, bt - l0)
                if cur_mv > max_mv:
                    max_mv = cur_mv

            brk = (c0 < bt if close_brk else l0 < bt) if d == 1 else (c0 > tp if close_brk else h0 > tp)
            done_1x = (touched and zr > 0 and max_mv >= 1.0 * zr)
            if brk or done_1x:
                zones.pop(j)
                continue

            if i - bn >= 1:
                rq = float(p["i_tstP"]) / 100.0
                if (d == 1 and c0 >= tp * (1.0 + rq)) or (d == -1 and c0 <= bt * (1.0 - rq)):
                    aw = True
                if aw and ((d == 1 and l0 <= tp and l0 >= bt) or (d == -1 and h0 >= bt and h0 <= tp)):
                    tc += 1
                    aw = False
                if tc > maxT:
                    zones.pop(j)
                    continue

            z["tc"], z["aw"], z["touched"], z["max_mv"] = tc, aw, touched, max_mv

        if i >= closed_end or i <= (int(p["i_maxBC"]) + int(p["i_maxLC"]) + 2):
            continue

        for q in range(int(p["i_minLC"]), int(p["i_maxLC"]) + 1):
            lo_idx = i - (q - 1)
            if lo_idx < 0: continue
            loO = O[lo_idx]
            if loO <= 0: continue
            loBd = abs(c0 - loO)
            dir_v = 1 if c0 > loO else -1
            if (p["i_side"] == "Only Demand" and dir_v != 1) or (p["i_side"] == "Only Supply" and dir_v != -1): continue
            loPct = (loBd / loO) * 100.0
            ok = loPct >= (float(p["i_minLP"]) if q == 1 else max(float(p["i_minLP"]), 8.0))
            mRq = float(p["i_minLP"]) if q == 1 else float(p["i_eachLP"])
            hasCleanLo = False
            for k in range(q):
                ki = i - k
                if ki < 0 or O[ki] <= 0: ok = False; break
                cB, cR = abs(C[ki] - O[ki]), max(H[ki] - L[ki], 0.0001)
                cBodyPct = (cB / O[ki]) * 100.0
                if cBodyPct > 4.0 and cB > (cR * 0.45): hasCleanLo = True
                if (dir_v == 1 and C[ki] <= O[ki]) or (dir_v == -1 and C[ki] >= O[ki]) or cBodyPct < mRq: ok = False

            if ok and hasCleanLo:
                bBc, bTp, bBt, bSIdx = 0, 0.0, 0.0, -1
                for bc in range(1, int(p["i_maxBC"]) + 1):
                    if i - q - bc < 0: break
                    bOk, sp = True, False
                    q0 = i - q
                    aH, aL = H[q0], L[q0]
                    mxB, mnB = max(O[q0], C[q0]), min(O[q0], C[q0])
                    pH, pL, pMx, pMn = aH, aL, mxB, mnB
                    mBd, mBPct = 0.0, 0.0
                    for b in range(bc):
                        oi = i - (q + b)
                        if O[oi] <= 0: bOk = False; break
                        bd, bPct = abs(C[oi] - O[oi]), (abs(C[oi] - O[oi]) / O[oi]) * 100.0
                        if bPct > float(p["i_maxBB"]): bOk = False
                        if b > 0:
                            oi_prev = i - (q + b - 1)
                            gp = max(min(O[oi_prev], C[oi_prev]) - max(O[oi], C[oi]), min(O[oi], C[oi]) - max(O[oi_prev], C[oi_prev]))
                            if gp > (wA * 0.45) or ((gp / O[oi]) * 100.0) > 1.5: sp = True
                        mBd, mBPct = max(mBd, bd), max(mBPct, bPct)
                        aH, aL = max(aH, H[oi]), min(aL, L[oi])
                        mxB, mnB = max(mxB, max(O[oi], C[oi])), min(mnB, min(O[oi], C[oi]))
                        if not sp:
                            pH, pL = max(pH, H[oi]), min(pL, L[oi])
                            pMx, pMn = max(pMx, max(O[oi], C[oi])), min(pMn, min(O[oi], C[oi]))
                    if not bOk: break
                    li = i - (q + bc)
                    if li < 0 or O[li] <= 0: break
                    liB, liP = abs(C[li] - O[li]), (abs(C[li] - O[li]) / O[li]) * 100.0
                    isRev = (dir_v == 1 and C[li] < O[li]) or (dir_v == -1 and C[li] > O[li])
                    uH, uL = (H[q0] if isRev else pH), (L[q0] if isRev else pL)
                    uMx, uMn = (max(O[q0], C[q0]) if isRev else pMx), (min(O[q0], C[q0]) if isRev else pMn)
                    tightBase = (bc < 3) or ((uH - uL) <= (wA * 1.4))
                    if tightBase and liP >= 2.8 and liB >= (wA * 0.55) and loBd >= (mBd * (1.8 if mBPct > 3.5 else 1.3)) and uL > 0:
                        w2w = ((uH - uL) / uL * 100.0) <= float(p["i_w2wP"])
                        q_after = i - (q - 1)
                        expL, expH, prox_m = min(aL, L[q_after]), max(aH, H[q_after]), str(p["i_prox"])
                        if dir_v == 1:
                            zBt = expL if p["i_exp"] else aL
                            zTp = uH if (prox_m == "Wick to Wick" or w2w) else (uMx if prox_m == "Body to Wick" else (uH if (uH - uMx) <= (uMx - zBt) * 0.35 else uMx))
                        else:
                            zTp = expH if p["i_exp"] else aH
                            zBt = uL if (prox_m == "Wick to Wick" or w2w) else (uMn if prox_m == "Body to Wick" else (uL if (uMn - uL) <= (expH - uMn) * 0.35 else uMn))
                        if (zTp - zBt) > 0 and loBd >= (float(p["i_minLB"]) * max(uMx - uMn, 0.0001)) and loBd >= ((zTp - zBt) * 0.45) and (c0 >= zTp if dir_v == 1 else c0 <= zBt):
                            bBc, bTp, bBt, bSIdx = bc, zTp, zBt, i - (q + bc - 1)

                if bBc > 0 and bSIdx >= min_bar_idx:
                    if not any(z["bn"] == bSIdx for z in zones):
                        zones.insert(0, {"d": dir_v, "tp": bTp, "bt": bBt, "en": i, "bn": bSIdx, "created_dt": idx_ts[i].strftime("%Y-%m-%d"), "tc": 0, "fl": False, "aw": False, "touched": False, "max_mv": 0.0, "lo_pct": round(loPct, 2)})
                        break

    return _finalize_zones(_apply_overlap_tested(zones, maxT), float(C[-1]), p, max_d=int(p["i_maxD"]), max_s=int(p["i_maxS"]))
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
        if i >= closed_end: continue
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
                        ym_v = int(df.index[i])
                        cdt = f"{ym_v // 12:04d}-{(ym_v % 12) + 1:02d}-01"
                        zones.insert(0, {"d": d, "tp": zTp, "bt": zBt, "en": i - (lo - 1), "created_dt": cdt, "tc": itc, "fl": (itc > 0), "touched": (itc > 0), "max_mv": 0.0, "lo_pct": round((loBd / loRef) * 100.0, 2) if loRef > 0 else 0.0})
    return _finalize_zones(_apply_overlap_tested(zones, maxT), float(C[-1]), p)

def scan_pine(df_raw, p):
    idx = pd.to_datetime(df_raw.index)
    if getattr(idx, "tz", None) is not None: idx = idx.tz_localize(None)
    wk_grp = (idx - pd.to_timedelta(idx.weekday, unit="D")).normalize()
    grp = idx.normalize() if p["tf"] == "1D" else (wk_grp if p["tf"] == "1W" else (idx.year * 12 + (idx.month - 1) if p["tf"] == "1M" else (idx.year * 4 + (idx.month - 1) // 3 if p["tf"] == "3M" else (idx.year * 2 + (idx.month - 1) // 6 if p["tf"] == "6M" else idx.year))))
    df = df_raw.groupby(grp, sort=True).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    if p["tf"] == "1D": return _scan_daily(df, p)
    if p["tf"] == "1W": return _scan_weekly(df, p)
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
                    if itc <= maxT:
                        gv = int(df.index[i])
                        cdt = f"{gv // 4:04d}-{((gv % 4) * 3) + 1:02d}-01" if p["tf"] == "3M" else (f"{gv // 2:04d}-{((gv % 2) * 6) + 1:02d}-01" if p["tf"] == "6M" else f"{gv:04d}-01-01")
                        zones.insert(0, {"d": d, "tp": zTp, "bt": zBt, "en": i - (lo - 1), "created_dt": cdt, "tc": itc, "fl": (itc > 0), "touched": (itc > 0), "max_mv": 0.0, "lo_pct": lo_pct})
    return _finalize_zones(_apply_overlap_tested(zones, maxT), float(C[-1]), p)
