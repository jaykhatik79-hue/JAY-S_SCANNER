import streamlit as st
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from se_engine import TFS, get_shared_codes, parse_pine, scan_pine
from se_view import tg_send, build_normal_msg, render_zone_cards, render_pulse_ring, render_rocket_bg, make_zone_uid

TF_UI_MAP = [("D", "1D"), ("W", "1W"), ("M", "1M"), ("Q", "3M"), ("HY", "6M"), ("Y", "1Y")]
TF_SHORT = {"1D": "D", "1W": "W", "1M": "M", "3M": "Q", "6M": "HY", "1Y": "Y"}
HTF_SET = {"1M", "3M", "6M", "1Y", "M", "Q", "HY", "Y"}
TF_RANK = {"1D": 1, "D": 1, "1W": 2, "W": 2, "1M": 3, "M": 3, "3M": 4, "Q": 4, "6M": 5, "HY": 5, "1Y": 6, "Y": 6}

PSU_BANKS = {"SBIN", "PNB", "BANKBARODA", "CANBK", "UNIONBANK", "INDIANB", "IOB", "UCOBANK", "CENTRALBK", "MAHABANK", "BANKINDIA", "PSB"}
PVT_BANKS = {"HDFCBANK", "ICICIBANK", "KOTAKBANK", "AXISBANK", "INDUSINDBK", "FEDERALBNK", "IDFCFIRSTB", "BANDHANBNK", "RBLBANK", "AUBANK", "CUB", "KARURVYSYA", "YESBANK", "SOUTHBANK", "DCBBANK", "CSBBANK", "J&KBANK"}

_N500_FALLBACK = {
    "BAJAJHLDNG": "EX BANK", "ABCAPITAL": "EX BANK", "LTF": "EX BANK", "POONAWALLA": "EX BANK",
    "M&MFIN": "EX BANK", "SUNDARMFIN": "EX BANK", "MANAPPURAM": "EX BANK", "IIFL": "EX BANK",
    "CDSL": "EX BANK", "BSE": "EX BANK", "MCX": "EX BANK", "CAMS": "EX BANK", "ANGELONE": "EX BANK",
    "MOTILALOFS": "EX BANK", "360ONE": "EX BANK", "NUVAMA": "EX BANK", "NAM-INDIA": "EX BANK",
    "UTIAMC": "EX BANK", "STARHEALTH": "EX BANK", "NIACL": "EX BANK", "GICRE": "EX BANK",
    "KANSAINER": "NIFTY CHEMICALS", "AKZOINDIA": "NIFTY CHEMICALS", "BERGEPAINT": "NIFTY CONSUMPTION",
    "ASIANPAINT": "NIFTY CONSUMPTION", "PIDILITIND": "NIFTY CHEMICALS", "AARTIIND": "NIFTY CHEMICALS",
    "DEEPAKNTR": "NIFTY CHEMICALS", "NAVINFLUOR": "NIFTY CHEMICALS", "SRF": "NIFTY CHEMICALS",
    "TATACHEM": "NIFTY CHEMICALS", "PIIND": "NIFTY CHEMICALS", "UPL": "NIFTY CHEMICALS",
    "ATUL": "NIFTY CHEMICALS", "FLUOROCHEM": "NIFTY CHEMICALS", "CLEAN": "NIFTY CHEMICALS",
    "FINEORG": "NIFTY CHEMICALS", "ALKYLAMINE": "NIFTY CHEMICALS", "BALAMINES": "NIFTY CHEMICALS",
    "PRICOLLTD": "NIFTY AUTO", "ENDURANCE": "NIFTY AUTO", "SONACOMS": "NIFTY AUTO",
    "UNOMINDA": "NIFTY AUTO", "EXIDEIND": "NIFTY AUTO", "ARE&M": "NIFTY AUTO", "SCHAEFFLER": "NIFTY AUTO",
    "TIMKEN": "NIFTY AUTO", "SKFINDIA": "NIFTY AUTO", "CEATLTD": "NIFTY AUTO", "APOLLOTYRE": "NIFTY AUTO",
    "JKTYRE": "NIFTY AUTO", "BALKRISIND": "NIFTY AUTO", "MRF": "NIFTY AUTO", "TVSMOTOR": "NIFTY AUTO",
    "BHARATFORG": "NIFTY AUTO", "MOTHERSON": "NIFTY AUTO", "MSUMI": "NIFTY AUTO", "BOSCHLTD": "NIFTY AUTO",
    "FDC": "NIFTY PHARMA", "AJANTPHARM": "NIFTY PHARMA", "GLAND": "NIFTY PHARMA", "NATCOPHARM": "NIFTY PHARMA",
    "LAURUSLABS": "NIFTY PHARMA", "GRANULES": "NIFTY PHARMA", "IPCALAB": "NIFTY PHARMA", "ALKEM": "NIFTY PHARMA",
    "ABBOTINDIA": "NIFTY PHARMA", "SANOFI": "NIFTY PHARMA", "PFIZER": "NIFTY PHARMA", "GLAXO": "NIFTY PHARMA",
    "JBCHEPHARM": "NIFTY PHARMA", "ERIS": "NIFTY PHARMA", "MANKIND": "NIFTY PHARMA", "SYNGENE": "NIFTY PHARMA",
    "OBEROIRLTY": "NIFTY REALTY", "BRIGADE": "NIFTY REALTY", "SOBHA": "NIFTY REALTY", "PRESTIGE": "NIFTY REALTY",
    "PHOENIXLTD": "NIFTY REALTY", "LODHA": "NIFTY REALTY", "GODREJPROP": "NIFTY REALTY", "DLF": "NIFTY REALTY",
    "COFORGE": "NIFTY IT", "PERSISTENT": "NIFTY IT", "MPHASIS": "NIFTY IT", "LTIM": "NIFTY IT",
    "LTTS": "NIFTY IT", "KPITTECH": "NIFTY IT", "TATAELXSI": "NIFTY IT", "CYIENT": "NIFTY IT", "SONATSOFTW": "NIFTY IT",
}

def _map_fin_sector(sym: str, raw_sec: str) -> str:
    s, sec = str(sym or "").strip().upper(), str(raw_sec or "").strip().upper()
    if s in PSU_BANKS or "PSU BANK" in sec or "PSU FIN" in sec: return "PSU BANK"
    if s in PVT_BANKS or "PVT BANK" in sec or "PRIVATE BANK" in sec: return "PVT BANK"
    if "FIN" in sec or "NBFC" in sec or "INSURANCE" in sec or "BANK" in sec: return "EX BANK"
    if sec in ("", "NIFTY 500", "OTHER", "GENERAL") and s in _N500_FALLBACK: return _N500_FALLBACK[s]
    return raw_sec

def _has_access(profs: dict, uch: str, admins: list, dl) -> bool:
    acl = profs.setdefault("_SE_ACL_", {"approved": list(admins), "pending": []})
    for a in admins:
        if a not in acl["approved"]: acl["approved"].append(a)
    if uch in admins or uch in acl["approved"]: return True
    st.markdown("### 🔒 SmartEye — Restricted Module")
    if uch in acl["pending"]: st.info("⏳ Your access request is pending Admin approval in Profile.")
    elif st.button("🔑 Request Access to SmartEye", use_container_width=True):
        acl["pending"].append(uch); dl.push_profiles_to_github(profs, f"Req {uch}")
        for adm in admins:
            sp = profs.get(adm, {}).get("wls", {}).get("Watchlist 1", {}).get("se_prefs", {})
            tg_send(sp.get("tg_tok", ""), sp.get("tg_cid", ""), f"🔑 <b>PRIJEX Request:</b> <b>{uch}</b>")
        st.rerun()
    return False
def _scan_one_symbol(args):
    sym, df_s, parsed_map, is_idx, raw_sb, sb, wt, slbl = args
    try:
        cmp = round(float(df_s["Close"].iloc[-1]), 2)
        sym_zones = []
        for tf, p in parsed_map.items():
            try:
                z_list = scan_pine(df_s, p)
            except Exception:
                z_list = []
            for z in z_list:
                px = round(z["tp"] if z["d"] == 1 else z["bt"], 2)
                ds = round(z["bt"] if z["d"] == 1 else z["tp"], 2)
                if (z["d"] == 1 and cmp < ds) or (z["d"] == -1 and cmp > ds):
                    continue
                in_z = (ds <= cmp <= px) if z["d"] == 1 else (px <= cmp <= ds)
                dp = round((cmp - px) / px * 100.0, 2) if px > 0 else 0.0
                stl = z.get("status", "🔥 In Zone" if in_z else "🟢 Fresh")
                sym_zones.append({
                    "d": z["d"], "tf": tf, "px": px, "ds": ds,
                    "in_z": (stl == "🔥 In Zone"), "dp": dp,
                    "tc": z["tc"], "fl": z["fl"], "status": stl,
                    "is_reacting": (stl == "🔥 In Zone"),
                    "lo_pct": z.get("lo_pct", 0.0),
                    "created_dt": str(z.get("created_dt", "")),
                })
        return sym, cmp, is_idx, sb, wt, slbl, sym_zones
    except Exception:
        return sym, 0.0, is_idx, sb, wt, slbl, []

def _collect_rows(scan_dmap: dict, act_tfs: list, codes: dict, se: dict, sym_wl_map: dict, custom_nm: str, dl, rtf_mode: bool = False, force_refresh: bool = False) -> list:
    cache_store = st.session_state.setdefault("_se_scan_cache_v3", {})
    if force_refresh:
        cache_store.clear()

    auto_secs = dl.get_auto_sectors(tuple(sorted(scan_dmap.keys()))) if hasattr(dl, "get_auto_sectors") else {}
    asecs = tuple(sorted({("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v) for v in auto_secs.values() if ("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v) in dl.ALL_IDX_NAMES}))
    lwts = dl.get_live_sector_weights(asecs) if hasattr(dl, "get_live_sector_weights") else {}
    scan_pool = list(dict.fromkeys(list(act_tfs) + [t for t in TFS if t in HTF_SET and codes.get(t)]))
    parsed_map = {tf: parse_pine(codes[tf], tf) for tf in scan_pool if codes.get(tf)}
    prox_lim = float(se.get("prox_rng", 1.5))

    to_compute, cached_results = [], {}
    for sym, df_s in scan_dmap.items():
        if df_s is None or df_s.empty:
            continue
        last_bar_key = f"{sym}|{len(df_s)}|{float(df_s['Close'].iloc[-1]):.2f}|{','.join(scan_pool)}"
        if last_bar_key in cache_store:
            cached_results[sym] = cache_store[last_bar_key]
        else:
            is_idx = 0 if sym in dl.ALL_IDX_NAMES else 1
            raw_sb = sym if is_idx == 0 else auto_secs.get(sym, dl.ALL_SEC_MAP.get(sym, "NIFTY 500"))
            api_sb = "NIFTY FIN SERVICE" if raw_sb in ("NIFTY PVT FIN", "NIFTY PSU FIN") else raw_sb
            wt = 100.0 if is_idx == 0 else float(lwts.get((api_sb, sym), dl.STK_WT.get(sym, 0.0)))
            sb = sym if is_idx == 0 else _map_fin_sector(sym, raw_sb)
            slbl = f"{sb} • INDEX" if is_idx == 0 else (f"{sb} • {wt:.2f}%" if wt > 0 else sb)
            to_compute.append((last_bar_key, (sym, df_s, parsed_map, is_idx, raw_sb, sb, wt, slbl)))

    if to_compute:
        with ThreadPoolExecutor(max_workers=16) as ex:
            for k, fut in [(k, ex.submit(_scan_one_symbol, arg)) for k, arg in to_compute]:
                res = fut.result()
                cache_store[k] = res
                cached_results[res[0]] = res

    rows = []
    for sym, res in cached_results.items():
        _, cmp, is_idx, sb, wt, slbl, sym_zones = res
        for sz in sym_zones:
            if sz["tf"] not in act_tfs:
                continue
            in_z, dp = sz["in_z"], sz["dp"]
            htf_hits = sorted(list({hz["tf"] for hz in sym_zones if hz["d"] == sz["d"] and hz["tf"] in HTF_SET and TF_RANK.get(hz["tf"], 0) >= TF_RANK.get(sz["tf"], 0) and hz["is_reacting"] and (hz["tf"] != sz["tf"] or hz["in_z"] or abs(hz["dp"]) <= 3.0)}), key=lambda x: TF_RANK.get(x, 0), reverse=True)
            rtf_htf = htf_hits[0] if htf_hits else ""
            is_rtf = bool(rtf_htf)
            stl = sz["status"]
            is_fresh = (stl == "🟢 Fresh")
            if rtf_mode and not is_rtf:
                continue
            if not rtf_mode and not (in_z or abs(dp) <= prox_lim):
                continue
            rows.append({
                "_d": sz["d"], "_sec_raw": sb, "_is_idx": is_idx,
                "Sec_Wt": round(wt, 2) if wt > 0 else "", "_ad": abs(dp),
                "Stock": sym, "Sector (Wt%)": slbl,
                "Watchlist": sym_wl_map.get(sym, custom_nm),
                "TF": sz["tf"], "Status": stl, "Is_Fresh": is_fresh,
                "In_Zone": in_z, "Is_RTF": is_rtf,
                "RTF_HTF": rtf_htf if rtf_mode else "",
                "CMP": cmp, "Proximal": sz["px"], "Distal": sz["ds"],
                "Dist %": dp, "Leg-Out %": sz["lo_pct"],
                "_created_dt": sz.get("created_dt", ""),
            })
    return rows
def render_smarteye(dmap, u_data, uch, wch, custom_nm, cwl, hide_c_cols, dl, col_colors=None):
    profs = st.session_state.setdefault("profiles", {})
    admins = [a.strip().lower() for a in st.secrets.get("ADMIN_USERS", st.secrets.get("ADMIN_USER", "jay khatik")).split(",") if a.strip()]
    if not _has_access(profs, uch, admins, dl): return

    codes = get_shared_codes()
    se = u_data.setdefault("se_prefs", {"prox_rng": 1.5, "tg_trig": 0.5, "tg_tok": "", "tg_cid": "", "tg_head": "🚨 PRIJEX Sniper Alert", "tg_foot": "", "tg_fields": ["Direction (DEMAND/SUPPLY)", "Timeframe (TF)", "Proximal Price", "Distal Price", "CMP (Current Price)", "Distance %", "Sector & Weightage"], "auto_run": True})
    user_prof = profs.setdefault(uch, {})
    marks = user_prof.setdefault("zone_marks", {})
    stk_checks = user_prof.setdefault("stock_checks", {})

    def _today_ist() -> str:
        return pd.Timestamp.now(tz="Asia/Kolkata").strftime("%Y-%m-%d")

    def _on_mark(uid: str, action: str, sym: str = "", tf_str: str = ""):
        cur = marks.setdefault(uid, {"star": False, "chk": False, "ign": False, "note": ""})
        if action == "star": cur["star"] = not cur.get("star", False)
        elif action == "chk":
            new_chk = not cur.get("chk", False)
            cur["chk"] = new_chk
            s_up = str(sym or "").strip().upper()
            tf_s = TF_SHORT.get(str(tf_str or "").strip(), str(tf_str or "").strip())
            if s_up and new_chk:
                sc = stk_checks.setdefault(s_up, {"dt": _today_ist(), "tfs": []})
                sc["dt"] = _today_ist()
                if tf_s and tf_s not in sc["tfs"]:
                    sc["tfs"].append(tf_s)
        elif action == "ign": cur["ign"] = True
        elif action == "restore": cur["ign"] = False
        if not (cur.get("star") or cur.get("chk") or cur.get("ign") or str(cur.get("note", "")).strip()): marks.pop(uid, None)
        dl.push_profiles_to_github(profs, f"Mark {uch} {uid}"); st.rerun()

    def _on_note(uid: str, note_text: str):
        cur = marks.setdefault(uid, {"star": False, "chk": False, "ign": False, "note": ""})
        cur["note"] = str(note_text or "").strip()
        if not (cur.get("star") or cur.get("chk") or cur.get("ign") or cur["note"]): marks.pop(uid, None)
        dl.push_profiles_to_github(profs, f"Note {uch} {uid}"); st.rerun()

    r1_c1, r1_c2, r1_c3, r1_c4 = st.columns([0.95, 0.95, 1.45, 1.85])
    dir_key = f"se_dir_{uch}"
    st.session_state.setdefault(dir_key, "DEMAND")
    if r1_c1.button("🐂 DEMAND", use_container_width=True, type="primary" if st.session_state[dir_key] == "DEMAND" else "secondary", key=f"btn_dem_{uch}"): st.session_state[dir_key] = "DEMAND"; st.rerun()
    if r1_c2.button("🐻 SUPPLY", use_container_width=True, type="primary" if st.session_state[dir_key] == "SUPPLY" else "secondary", key=f"btn_sup_{uch}"): st.session_state[dir_key] = "SUPPLY"; st.rerun()

    all_secs = ["All Sectors"] + sorted(list(set(getattr(dl, "ALL_IDX_NAMES", [])) | {"PSU BANK", "PVT BANK", "EX BANK"}))
    sel_sec = r1_c3.selectbox("Special Sector", all_secs, index=0, label_visibility="collapsed", key=f"se_sec_{uch}")

    user_wls = user_prof.get("wls", {})
    wl_keys = list(user_wls.keys()) if user_wls else [wch]
    active_wls = [k for k in wl_keys if st.session_state.get(f"se_wlchk_{uch}_{k}", k == wch)] or ([wch] if wch in wl_keys else wl_keys[:1])
    wl_btn_lbl = f"📋 {user_wls.get(active_wls[0], {}).get('name', active_wls[0])}" if len(active_wls) == 1 else f"📋 Watchlists ({len(active_wls)})"
    with r1_c4.popover(wl_btn_lbl, use_container_width=True):
        p_a, p_b = st.columns(2)
        if p_a.button("✅ All", use_container_width=True, key=f"se_wlall_{uch}"):
            for k in wl_keys: st.session_state[f"se_wlchk_{uch}_{k}"] = True
            st.rerun()
        if p_b.button("↺ Current", use_container_width=True, key=f"se_wlrst_{uch}"):
            for k in wl_keys: st.session_state[f"se_wlchk_{uch}_{k}"] = (k == wch)
            st.rerun()
        sel_wls = [k for k in wl_keys if st.checkbox(f"{user_wls.get(k, {}).get('name', k)} ({k})" if user_wls.get(k, {}).get("name", k) != k else k, value=(k in active_wls), key=f"se_wlchk_{uch}_{k}")] or active_wls

    r2_left, r2_right = st.columns([2.6, 2.6])
    with r2_left:
        tf_cols = st.columns([0.55] + [1] * len(TF_UI_MAP))
        tf_cols[0].markdown("**TF**")
        act_tfs = [real_tf for i, (short_lbl, real_tf) in enumerate(TF_UI_MAP) if tf_cols[i + 1].checkbox(short_lbl, value=(real_tf in ("1D", "1W", "1M")), key=f"se_tf_{uch}_{real_tf}") and codes.get(real_tf)]
    with r2_right:
        f_c1, f_c2, f_c3 = st.columns([2.2, 0.65, 1.15])
        stat_filter = f_c1.selectbox("Status Filter", ["All Zones", "🆕 New After Check", "⭐ Starred Only", "🟢 Fresh Only", "🔥 In-Zone Only", "⚡ RTF (HTF Support)"], label_visibility="collapsed", key=f"se_stat_{uch}")
        refresh_now = f_c2.button("🔄", help="Refresh Scan", use_container_width=True, key=f"se_ref_{uch}")
        pulse_slot = f_c3.empty()

    pr_c1, pr_c2 = st.columns([1.1, 4.1])
    pr_c1.markdown("**Zone Proximity %**")
    new_prox = pr_c2.slider("Zone Proximity %", min_value=0.5, max_value=15.0, value=float(se.get("prox_rng", 1.5)), step=0.5, label_visibility="collapsed", key=f"se_prox_{uch}")
    if float(new_prox) != float(se.get("prox_rng", 1.5)):
        se["prox_rng"] = float(new_prox); dl.push_profiles_to_github(profs, f"Prox {uch}")

    if not act_tfs: st.info("Select at least one active Timeframe (D, W, M, Q, HY, Y)."); return
    if len(sel_wls) == 1 and sel_wls[0] == wch:
        sym_wl_map, scan_dmap = {s: custom_nm for s in cwl}, dmap
    else:
        all_tks, sym_wl_map = [], {}
        for wk in sel_wls:
            wd = user_wls.get(wk, {})
            for s in dl.clean_syms(wd.get("stocks", "")):
                sym_wl_map.setdefault(s, wd.get("name", wk)); all_tks.append(dl.to_yf_ticker(s))
        uniq_tks = tuple(dict.fromkeys(all_tks))
        if not uniq_tks: st.info("Selected watchlists have no stocks."); return
        scan_dmap = dl.get_hist(uniq_tks)

    if refresh_now: st.cache_data.clear()
    is_rtf_mode, prox_lim = (stat_filter == "⚡ RTF (HTF Support)"), float(se.get("prox_rng", 1.5))
    rows = _collect_rows(scan_dmap, act_tfs, codes, se, sym_wl_map, custom_nm, dl, rtf_mode=is_rtf_mode, force_refresh=refresh_now)
    if not rows:
        pulse_slot.markdown(render_pulse_ring(0, 0, st.session_state[dir_key]), unsafe_allow_html=True)
        st.info(f"No zones found within ±{prox_lim}% for selected filters."); return

    df_all = pd.DataFrame(rows).sort_values(by=["_ad", "Stock"], ascending=[True, True]).drop_duplicates(subset=["_d", "Stock"], keep="first")
    df_all["_uid"] = df_all.apply(lambda row: make_zone_uid(row.to_dict()), axis=1)
    df_all["_is_star"] = df_all["_uid"].apply(lambda u: bool(marks.get(u, {}).get("star", False)))
    df_all["_is_ign"] = df_all["_uid"].apply(lambda u: bool(marks.get(u, {}).get("ign", False)))

    def _enrich_check_info(row):
        s_up = str(row["Stock"]).strip().upper()
        sc = stk_checks.get(s_up)
        if not sc:
            return "", False
        chk_tfs = [t for t in sc.get("tfs", []) if t]
        chk_dt = str(sc.get("dt", "")).strip()
        crt_dt = str(row.get("_created_dt", "")).strip()
        is_new = bool(chk_dt and crt_dt and crt_dt > chk_dt)
        lbl = (", ".join(chk_tfs)) if chk_tfs else "Checked"
        return lbl, is_new

    enriched = df_all.apply(_enrich_check_info, axis=1)
    df_all["_chk_tfs_lbl"] = [x[0] for x in enriched]
    df_all["_is_new_zone"] = [x[1] for x in enriched]

    st.session_state.setdefault("se_sent", set())
    trig_lim = float(se.get("tg_trig", 0.5))
    for _, r in df_all[~df_all["_is_ign"]].iterrows():
        if bool(r["In_Zone"]) or (abs(float(r["Dist %"])) <= trig_lim):
            aid = f"{uch}_{r['TF']}_{r['Stock']}_{r['Proximal']}_{r['Status']}"
            if aid not in st.session_state["se_sent"]:
                st.session_state["se_sent"].add(aid); tg_send(se.get("tg_tok", ""), se.get("tg_cid", ""), build_normal_msg(se, r))

    if sel_sec != "All Sectors": df_all = df_all[df_all["_sec_raw"].str.upper() == sel_sec.upper()]
    if stat_filter == "🆕 New After Check": df_all = df_all[df_all["_is_new_zone"] == True]
    elif stat_filter == "⭐ Starred Only": df_all = df_all[df_all["_is_star"] == True]
    elif stat_filter == "🟢 Fresh Only": df_all = df_all[df_all["Is_Fresh"] == True]
    elif stat_filter == "🔥 In-Zone Only": df_all = df_all[df_all["In_Zone"] == True]

    df_active, df_ignored = df_all[~df_all["_is_ign"]].copy(), df_all[df_all["_is_ign"]].copy()
    dem_df, sup_df = df_active[df_active["_d"] == 1].copy(), df_active[df_active["_d"] == -1].copy()
    active_dir = st.session_state[dir_key]
    pulse_slot.markdown(render_pulse_ring(len(dem_df), len(sup_df), active_dir), unsafe_allow_html=True)
    render_rocket_bg(len(dem_df), len(sup_df))

    render_zone_cards(dem_df if active_dir == "DEMAND" else sup_df, max_prox=None if is_rtf_mode else prox_lim, marks=marks, on_mark=_on_mark, on_note=_on_note, is_ignored_sec=False, key_prefix="act")
    ign_dir_df = df_ignored[df_ignored["_d"] == (1 if active_dir == "DEMAND" else -1)].copy()
    if not ign_dir_df.empty:
        st.markdown("---")
        with st.expander(f"🚫 No Interested Zones ({len(ign_dir_df)})", expanded=False):
            render_zone_cards(ign_dir_df, max_prox=None, marks=marks, on_mark=_on_mark, on_note=_on_note, is_ignored_sec=True, key_prefix="ign")
