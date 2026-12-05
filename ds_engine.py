import pandas as pd

def extract_tf_zones(raw_df, sym, tf_short, rule, tcfg, gcfg):
    found = []
    try:
        if rule is None:
            df = raw_df.copy()
        else:
            df = raw_df.resample(rule).agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "Volume": "sum"
            }).dropna()

        if len(df) < 4:
            return found

        df["EMA20"] = df["Close"].ewm(span=min(20, len(df)), adjust=False).mean()
        df["EMA50"] = df["Close"].ewm(span=min(50, len(df)), adjust=False).mean()
        o, h, l, c, v = df["Open"].values, df["High"].values, df["Low"].values, df["Close"].values, df["Volume"].values
        cmp = float(c[-1])
        ema20, ema50 = float(df["EMA20"].iloc[-1]), float(df["EMA50"].iloc[-1])
        v_avg = float(pd.Series(v).iloc[-21:-1].mean()) if len(v) >= 21 else float(pd.Series(v).mean())

        for i in range(1, len(df) - 1):
            p_ref = float(c[i])
            if p_ref <= 0:
                continue
            li_pct = (abs(c[i - 1] - o[i - 1]) / p_ref) * 100.0
            if li_pct < tcfg["legin"]:
                continue
            legin_bull = c[i - 1] > o[i - 1]

            for b_len in range(1, gcfg["max_b"] + 1):
                b_end = i + b_len - 1
                if b_end + 1 >= len(df):
                    break
                ok_b, max_br = True, 0.0
                for k in range(i, b_end + 1):
                    rb = h[k] - l[k]
                    if rb <= 0:
                        ok_b = False
                        break
                    if ((rb / p_ref) * 100.0) > tcfg["b_rng"]:
                        ok_b = False
                        break
                    if ((abs(c[k] - o[k]) / rb) * 100.0) > tcfg["b_body"]:
                        ok_b = False
                        break
                    max_br = max(max_br, rb)
                if not ok_b:
                    continue

                bh, bl = max(h[i:b_end + 1]), min(l[i:b_end + 1])
                btop = max(max(o[i:b_end + 1]), max(c[i:b_end + 1]))
                bbot = min(min(o[i:b_end + 1]), min(c[i:b_end + 1]))

                for lo_cnt in range(1, 4):
                    lo_s, lo_e = b_end + 1, b_end + lo_cnt
                    if lo_e >= len(df):
                        break
                    bull = all(c[k] > o[k] for k in range(lo_s, lo_e + 1))
                    bear = all(c[k] < o[k] for k in range(lo_s, lo_e + 1))
                    if not bull and not bear:
                        continue

                    vol_r = round(float(max(v[lo_s:lo_e + 1])) / v_avg, 2) if v_avg > 0 else 1.0
                    if vol_r < gcfg["min_vol"]:
                        continue

                    sw_hi = max(h[max(0, i - 15):i])
                    sw_lo = min(l[max(0, i - 15):i])

                    if bull and c[lo_e] > bh:
                        lo_pct = round(((c[lo_e] - btop) / btop) * 100.0, 2)
                        if lo_pct < tcfg["legout"]:
                            continue
                        gap = o[lo_s] > bh
                        if gcfg["gap"] and not gap:
                            continue
                        if gcfg["ema"] == "Above 20 EMA" and cmp < ema20:
                            continue
                        if gcfg["ema"] == "Above 50 EMA" and cmp < ema50:
                            continue
                        prox, dist = round(btop, 2), round(min(bl, l[lo_s]), 2)
                        if cmp < dist or prox <= dist:
                            continue
                        sub = l[lo_e + 1:-1] if lo_e + 1 < len(df) - 1 else []
                        tch = len(sub) > 0 and min(sub) <= prox
                        if gcfg["fresh"] == "100% Untested" and tch:
                            continue
                        dp = round(((cmp - prox) / prox) * 100, 2)
                        rp = round(((prox - dist) / prox) * 100, 2)
                        lo_pts = round(c[lo_e] - prox, 2)
                        sc = min(10, 5 + (2 if not tch else 0) + (1 if lo_pct >= tcfg["legout"] * 1.3 or gap else 0) + (1 if vol_r >= 1.5 else 0) + (1 if b_len <= 2 else 0))
                        inz = dist <= cmp <= prox
                        st = "🔥 IN ZONE" if inz else ("⚡ NEAR ZONE" if dp <= gcfg["near"] else ("🚀 FRESH LEG-OUT" if lo_e >= len(df) - 2 else "Active"))
                        found.append({
                            "Stock": sym,
                            "Chart": "https://dhan.co",
                            "TF": tf_short,
                            "Zone": "🟢 DEMAND",
                            "Pattern": f"{'RBR' if legin_bull else 'DBR'} ({b_len}B/{lo_cnt}L)",
                            "Status": st,
                            "Score": f"{sc}/10 ({'A+' if sc >= 9 else ('A' if sc >= 7 else 'B')})",
                            "CMP": round(cmp, 2),
                            "Proximal": prox,
                            "Distal": dist,
                            "Dist %": dp,
                            "Risk %": rp,
                            "Leg Move %": lo_pct,
                            "Leg Pts": lo_pts,
                            "Origin": "🏆 Breakout" if c[lo_e] > sw_hi else "Swing",
                            "Leg-Out": "⚡ GAP" if gap else f"{lo_cnt}L",
                            "Vol(x)": vol_r,
                            "_p": 0 if inz else (1 if dp <= gcfg["near"] else 2),
                            "_ad": abs(dp),
                            "_sc": sc
                        })
                        break

                    elif bear and c[lo_e] < bl:
                        lo_pct = round(((bbot - c[lo_e]) / bbot) * 100.0, 2)
                        if lo_pct < tcfg["legout"]:
                            continue
                        gap = o[lo_s] < bl
                        if gcfg["gap"] and not gap:
                            continue
                        if gcfg["ema"] == "Above 20 EMA" and cmp > ema20:
                            continue
                        if gcfg["ema"] == "Above 50 EMA" and cmp > ema50:
                            continue
                        prox, dist = round(bbot, 2), round(max(bh, h[lo_s]), 2)
                        if cmp > dist or dist <= prox:
                            continue
                        sub = h[lo_e + 1:-1] if lo_e + 1 < len(df) - 1 else []
                        tch = len(sub) > 0 and max(sub) >= prox
                        if gcfg["fresh"] == "100% Untested" and tch:
                            continue
                        dp = round(((prox - cmp) / prox) * 100, 2)
                        rp = round(((dist - prox) / prox) * 100, 2)
                        lo_pts = round(prox - c[lo_e], 2)
                        sc = min(10, 5 + (2 if not tch else 0) + (1 if lo_pct >= tcfg["legout"] * 1.3 or gap else 0) + (1 if vol_r >= 1.5 else 0) + (1 if b_len <= 2 else 0))
                        inz = prox <= cmp <= dist
                        st = "🔥 IN ZONE" if inz else ("⚡ NEAR ZONE" if dp <= gcfg["near"] else ("🔻 FRESH LEG-OUT" if lo_e >= len(df) - 2 else "Active"))
                        found.append({
                            "Stock": sym,
                            "Chart": "https://dhan.co",
                            "TF": tf_short,
                            "Zone": "🔴 SUPPLY",
                            "Pattern": f"{'RBD' if legin_bull else 'DBD'} ({b_len}B/{lo_cnt}L)",
                            "Status": st,
                            "Score": f"{sc}/10 ({'A+' if sc >= 9 else ('A' if sc >= 7 else 'B')})",
                            "CMP": round(cmp, 2),
                            "Proximal": prox,
                            "Distal": dist,
                            "Dist %": dp,
                            "Risk %": rp,
                            "Leg Move %": lo_pct,
                            "Leg Pts": lo_pts,
                            "Origin": "🏆 Breakdown" if c[lo_e] < sw_lo else "Swing",
                            "Leg-Out": "⚡ GAP" if gap else f"{lo_cnt}L",
                            "Vol(x)": vol_r,
                            "_p": 0 if inz else (1 if dp <= gcfg["near"] else 2),
                            "_ad": abs(dp),
                            "_sc": sc
                        })
                        break
    except Exception:
        pass
    return found

def scan_all_tf(data_map, tf_cfgs, gcfg):
    tfs = [("1Y", "YE"), ("6M", "6ME"), ("3M", "QE"), ("1M", "ME"), ("1W", "W-FRI"), ("1D", None)]
    omap = {"1Y": 0, "6M": 1, "3M": 2, "1M": 3, "1W": 4, "1D": 5}
    all_z = []
    for sym, rdf in data_map.items():
        sz = []
        for tfs_n, r in tfs:
            zl = extract_tf_zones(rdf, sym, tfs_n, r, tf_cfgs[tfs_n], gcfg)
            if zl:
                zl.sort(key=lambda x: (x["_p"], x["_ad"]))
                kept = []
                for item in zl:
                    if not any(abs(item["Proximal"] - k["Proximal"]) / item["Proximal"] < 0.02 and item["Zone"] == k["Zone"] for k in kept):
                        kept.append(item)
                max_n = tf_cfgs[tfs_n]["max_z"]
                sz.extend(kept if max_n == 0 else kept[:max_n])
        for z in sz:
            al = sorted(
                list(set([z["TF"]] + [o["TF"] for o in sz if o["TF"] != z["TF"] and o["Zone"] == z["Zone"] and abs(o["Proximal"] - z["Proximal"]) / z["Proximal"] <= 0.05])),
                key=lambda x: omap[x]
            )
            z["Aligned TFs"] = f"🌟 {' + '.join(al)} ({len(al)} TF)" if len(al) >= 2 else f"{z['TF']} (1 TF)"
            z["_tfc"] = len(al)
            all_z.append(z)
    return pd.DataFrame(all_z) if all_z else pd.DataFrame()
    
