import streamlit as st
import pandas as pd
import threading
from concurrent.futures import ThreadPoolExecutor
from se_engine import TFS, get_shared_codes, parse_pine, scan_pine
from se_view import tg_send, build_normal_msg, render_zone_cards, render_pulse_ring, render_rocket_bg, make_zone_uid

TF_UI_MAP = [("D", "1D"), ("W", "1W"), ("M", "1M"), ("Q", "3M"), ("HY", "6M"), ("Y", "1Y")]
TF_SHORT = {"1D": "D", "1W": "W", "1M": "M", "3M": "Q", "6M": "HY", "1Y": "Y"}
HTF_SET = {"1M", "3M", "6M", "1Y", "M", "Q", "HY", "Y"}
TF_RANK = {"1D": 1, "D": 1, "1W": 2, "W": 2, "1M": 3, "M": 3, "3M": 4, "Q": 4, "6M": 5, "HY": 5, "1Y": 6, "Y": 6}
TF_DEFAULT_PROX = {"1D": 5.0, "1W": 5.0, "1M": 10.0, "3M": 10.0, "6M": 10.0, "1Y": 10.0}
COINC_PAIR = {"1M": "1D", "3M": "1W", "6M": "1M", "1Y": "3M"}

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
def _zones_coincide(hz: dict, lz: dict) -> bool:
    if hz["d"] != lz["d"]:
        return False
    h_hi, h_lo = max(hz["px"], hz["ds"]), min(hz["px"], hz["ds"])
    l_hi, l_lo = max(lz["px"], lz["ds"]), min(lz["px"], lz["ds"])
    ov = min(h_hi, l_hi) - max(h_lo, l_lo)
    if ov > 0:
        return True
    mid_l = (l_hi + l_lo) * 0.5
    tol = abs(h_hi - h_lo) * 0.15
    return (h_lo - tol) <= mid_l <= (h_hi + tol)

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

def _collect_rows(scan_dmap: dict, act_tfs: list, codes: dict, sym_wl_map: dict, custom_nm: str, dl, rtf_mode: bool = False, force_refresh: bool = False) -> list:
    cache_store = st.session_state.setdefault("_se_scan_cache_v8", {})
    if force_refresh:
        cache_store.clear()

    auto_secs = dl.get_auto_sectors(tuple(sorted(scan_dmap.keys()))) if hasattr(dl, "get_auto_sectors") else {}
    asecs = tuple(sorted({("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v) for v in auto_secs.values() if ("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v) in dl.ALL_IDX_NAMES}))
    lwts = dl.get_live_sector_weights(asecs) if hasattr(dl, "get_live_sector_weights") else {}
    needed_ltfs = [COINC_PAIR[t] for t in act_tfs if t in COINC_PAIR and codes.get(COINC_PAIR[t])]
    scan_pool = list(dict.fromkeys(list(act_tfs) + needed_ltfs + [t for t in TFS if t in HTF_SET and codes.get(t)]))
    parsed_map = {tf: parse_pine(codes[tf], tf) for tf in scan_pool if codes.get(tf)}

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
            tf_prox = float(TF_DEFAULT_PROX.get(sz["tf"], 10.0))
            htf_hits = sorted(list({hz["tf"] for hz in sym_zones if hz["d"] == sz["d"] and hz["tf"] in HTF_SET and TF_RANK.get(hz["tf"], 0) >= TF_RANK.get(sz["tf"], 0) and hz["is_reacting"] and (hz["tf"] != sz["tf"] or hz["in_z"] or abs(hz["dp"]) <= 3.0)}), key=lambda x: TF_RANK.get(x, 0), reverse=True)
            rtf_htf = htf_hits[0] if htf_hits else ""
            is_rtf = bool(rtf_htf)
            stl = sz["status"]
            is_fresh = (stl == "🟢 Fresh")
            if rtf_mode and not is_rtf:
                continue
            if not rtf_mode and not (in_z or abs(dp) <= tf_prox):
                continue

            coinc_ltf = ""
            req_ltf = COINC_PAIR.get(sz["tf"])
            if req_ltf and any(lz["tf"] == req_ltf and _zones_coincide(sz, lz) for lz in sym_zones):
                coinc_ltf = TF_SHORT.get(req_ltf, req_ltf)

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
                "_coinc_ltf": coinc_ltf,
            })
    return rows
def _bg_push_profiles(dl, profs_copy: dict, msg: str):
    def _job():
        try:
            dl.push_profiles_to_github(profs_copy, msg)
        except Exception:
            pass
    threading.Thread(target=_job, daemon=True).start()

def render_smarteye(dmap, u_data, uch, wch, custom_nm, cwl, hide_c_cols, dl, col_colors=None):
    profs = st.session_state.setdefault("profiles", {})
    admins = [a.strip().lower() for a in st.secrets.get("ADMIN_USERS", st.secrets.get("ADMIN_USER", "jay khatik")).split(",") if a.strip()]
    if not _has_access(profs, uch, admins, dl): return

    codes = get_shared_codes()
    se = u_data.setdefault("se_prefs", {"tg_trig": 0.5, "tg_tok": "", "tg_cid": "", "tg_head": "🚨 PRIJEX Sniper Alert", "tg_foot": "", "tg_fields": ["Direction (DEMAND/SUPPLY)", "Timeframe (TF)", "Proximal Price", "Distal Price", "CMP (Current Price)", "Distance %", "Sector & Weightage"], "auto_run": True})
    user_prof = profs.setdefault(uch, {})
    cloud_marks = user_prof.setdefault("zone_marks", {})
    local_marks = st.session_state.setdefault(f"_se_local_marks_{uch}", {})
    for k_u, v_m in local_marks.items():
        if v_m is None:
            cloud_marks.pop(k_u, None)
        else:
            cloud_marks[k_u] = dict(v_m)
    marks = cloud_marks

    seen_zones = user_prof.setdefault("seen_zones", {})
    locked_uids_key = f"_se_locked_uids_{uch}"
    locked_sig_key = f"_se_locked_sig_{uch}"
    st.session_state.setdefault(locked_uids_key, set())
    st.session_state.setdefault(locked_sig_key, "")

    today_str = pd.Timestamp.now(tz="Asia/Kolkata").strftime("%Y-%m-%d")

    def _reset_lock():
        st.session_state[locked_uids_key] = set()
        st.session_state[locked_sig_key] = ""

    def _sync_mark_to_cloud(uid: str, cur_obj: dict | None, tag: str):
        if cur_obj is None:
            marks.pop(uid, None)
            local_marks[uid] = None
        else:
            marks[uid] = dict(cur_obj)
            local_marks[uid] = dict(cur_obj)
        _bg_push_profiles(dl, profs, f"{tag} {uch} {uid}")

    def _on_mark(uid: str, action: str):
        cur = dict(marks.get(uid, {"star": False, "chk": False, "ign": False, "note": ""}))
        if action == "star":
            cur["star"] = not cur.get("star", False)
            is_empty = not (cur.get("star") or cur.get("chk") or cur.get("ign") or str(cur.get("note", "")).strip())
            _sync_mark_to_cloud(uid, None if is_empty else cur, "Star")
            st.rerun()
        elif action == "chk":
            new_chk = not cur.get("chk", False)
            cur["chk"] = new_chk
            if new_chk:
                seen_zones[uid] = "1970-01-01"
                st.session_state[locked_uids_key].add(uid)
            is_empty = not (cur.get("star") or cur.get("chk") or cur.get("ign") or str(cur.get("note", "")).strip())
            _sync_mark_to_cloud(uid, None if is_empty else cur, "Chk")
            st.toast("✅ Checked & Saved" if new_chk else "☑️ Unchecked")
        elif action == "ign":
            cur["ign"] = True
            st.session_state[locked_uids_key].discard(uid)
            _sync_mark_to_cloud(uid, cur, "Ign")
            st.rerun()
        elif action == "restore":
            cur["ign"] = False
            is_empty = not (cur.get("star") or cur.get("chk") or cur.get("ign") or str(cur.get("note", "")).strip())
            _sync_mark_to_cloud(uid, None if is_empty else cur, "Rst")
            st.rerun()

    def _on_note(uid: str, note_text: str):
        cur = dict(marks.get(uid, {"star": False, "chk": False, "ign": False, "note": ""}))
        cur["note"] = str(note_text or "").strip()
        is_empty = not (cur.get("star") or cur.get("chk") or cur.get("ign") or cur["note"])
        _sync_mark_to_cloud(uid, None if is_empty else cur, "Note")
        st.rerun()

    def _on_remove_wl(sym_to_rm: str):
        s_rm = str(sym_to_rm or "").strip().upper()
        if not s_rm:
            return
        user_wls_map = user_prof.get("wls", {})
        changed = False
        for wk, wd in user_wls_map.items():
            cur_list = dl.clean_syms(wd.get("stocks", ""))
            new_list = [x for x in cur_list if x.upper() != s_rm]
            if len(new_list) != len(cur_list):
                wd["stocks"] = ", ".join(new_list)
                changed = True
        if changed:
            _reset_lock()
            _bg_push_profiles(dl, profs, f"Remove {s_rm} {uch}")
            st.toast(f"🗑️ {s_rm} removed from Watchlist!")
            st.rerun()
    r1_c1, r1_c2, r1_c3, r1_c4, r1_c5, r1_c6, r1_c7, r1_c8 = st.columns([0.9, 0.9, 1.35, 1.35, 1.15, 1.25, 0.52, 1.3])
    dir_key = f"se_dir_{uch}"
    st.session_state.setdefault(dir_key, "DEMAND")
    if r1_c1.button("🐂 DEMAND", use_container_width=True, type="primary" if st.session_state[dir_key] == "DEMAND" else "secondary", key=f"btn_dem_{uch}"):
        _reset_lock(); st.session_state[dir_key] = "DEMAND"; st.rerun()
    if r1_c2.button("🐻 SUPPLY", use_container_width=True, type="primary" if st.session_state[dir_key] == "SUPPLY" else "secondary", key=f"btn_sup_{uch}"):
        _reset_lock(); st.session_state[dir_key] = "SUPPLY"; st.rerun()

    all_secs = ["All Sectors"] + sorted(list(set(getattr(dl, "ALL_IDX_NAMES", [])) | {"PSU BANK", "PVT BANK", "EX BANK"}))
    sel_sec = r1_c3.selectbox("Sector", all_secs, index=0, label_visibility="collapsed", key=f"se_sec_{uch}")

    user_wls = user_prof.get("wls", {})
    wl_keys = list(user_wls.keys()) if user_wls else [wch]
    active_wls = [k for k in wl_keys if st.session_state.get(f"se_wlchk_{uch}_{k}", k == wch)] or ([wch] if wch in wl_keys else wl_keys[:1])
    wl_btn_lbl = f"📋 {user_wls.get(active_wls[0], {}).get('name', active_wls[0])}" if len(active_wls) == 1 else f"📋 WLs ({len(active_wls)})"
    with r1_c4.popover(wl_btn_lbl, use_container_width=True):
        p_a, p_b = st.columns(2)
        if p_a.button("✅ All", use_container_width=True, key=f"se_wlall_{uch}"):
            for k in wl_keys: st.session_state[f"se_wlchk_{uch}_{k}"] = True
            _reset_lock(); st.rerun()
        if p_b.button("↺ Current", use_container_width=True, key=f"se_wlrst_{uch}"):
            for k in wl_keys: st.session_state[f"se_wlchk_{uch}_{k}"] = (k == wch)
            _reset_lock(); st.rerun()
        sel_wls = [k for k in wl_keys if st.checkbox(f"{user_wls.get(k, {}).get('name', k)} ({k})" if user_wls.get(k, {}).get("name", k) != k else k, value=(k in active_wls), key=f"se_wlchk_{uch}_{k}")] or active_wls

    cur_short_tfs = [s for s, rtf in TF_UI_MAP if st.session_state.get(f"se_tf_{uch}_{rtf}", rtf in ("1D", "1W", "1M")) and codes.get(rtf)]
    tf_btn_lbl = f"⏱️ TF ({','.join(cur_short_tfs)})" if cur_short_tfs else "⏱️ TF (None)"
    with r1_c5.popover(tf_btn_lbl, use_container_width=True):
        act_tfs = []
        for short_lbl, real_tf in TF_UI_MAP:
            if st.checkbox(f"{short_lbl} ({real_tf})", value=(real_tf in ("1D", "1W", "1M")), key=f"se_tf_{uch}_{real_tf}") and codes.get(real_tf):
                act_tfs.append(real_tf)

    flt_opts = [("new", "🆕 New Zones"), ("star", "⭐ Starred Only"), ("fresh", "🟢 Fresh Only"), ("inz", "🔥 In-Zone Only"), ("rtf", "⚡ RTF (HTF Support)")]
    active_flts = [fk for fk, _ in flt_opts if st.session_state.get(f"se_flt_{uch}_{fk}", False)]
    flt_btn_lbl = f"🎯 Filters ({len(active_flts)})" if active_flts else "🎯 All Zones"
    with r1_c6.popover(flt_btn_lbl, use_container_width=True):
        if active_flts and st.button("🧹 Clear All Filters", key=f"se_fltclr_{uch}", use_container_width=True):
            for fk, _ in flt_opts: st.session_state[f"se_flt_{uch}_{fk}"] = False
            _reset_lock(); st.rerun()
        chosen_flts = set()
        for fk, flbl in flt_opts:
            if st.checkbox(flbl, value=False, key=f"se_flt_{uch}_{fk}"):
                chosen_flts.add(fk)

    refresh_now = r1_c7.button("🔄", help="Refresh Scan", use_container_width=True, key=f"se_ref_{uch}")
    pulse_slot = r1_c8.empty()

    cur_sig = f"{st.session_state[dir_key]}|{sel_sec}|{','.join(sorted(sel_wls))}|{','.join(sorted(act_tfs))}|{','.join(sorted(chosen_flts))}"
    if refresh_now or st.session_state.get(locked_sig_key) != cur_sig:
        _reset_lock()
        st.session_state[locked_sig_key] = cur_sig
    if refresh_now:
        st.cache_data.clear()

    if not act_tfs: st.info("Select at least one Timeframe from ⏱️ TF dropdown."); return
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

    is_rtf_mode = ("rtf" in chosen_flts)
    rows = _collect_rows(scan_dmap, act_tfs, codes, sym_wl_map, custom_nm, dl, rtf_mode=is_rtf_mode, force_refresh=refresh_now)
    if not rows:
        pulse_slot.markdown(render_pulse_ring(0, 0, st.session_state[dir_key]), unsafe_allow_html=True)
        st.info("No zones found within default range (D/W: ±5%, M/Q/HY/Y: ±10%)."); return

    df_all = pd.DataFrame(rows).sort_values(by=["_ad", "Stock"], ascending=[True, True]).drop_duplicates(subset=["_d", "Stock"], keep="first")
    df_all["_uid"] = df_all.apply(lambda row: make_zone_uid(row.to_dict()), axis=1)
    df_all["_is_star"] = df_all["_uid"].apply(lambda u: bool(marks.get(u, {}).get("star", False)))
    df_all["_is_chk"] = df_all["_uid"].apply(lambda u: bool(marks.get(u, {}).get("chk", False)))
    df_all["_is_ign"] = df_all["_uid"].apply(lambda u: bool(marks.get(u, {}).get("ign", False)))

    seen_dirty = False
    today_dt = pd.Timestamp(today_str)
    new_flags = []
    for _, row in df_all.iterrows():
        uid = row["_uid"]
        is_c = bool(row["_is_chk"])
        if uid not in seen_zones:
            seen_zones[uid] = "1970-01-01" if is_c else today_str
            seen_dirty = True
        first_dt_str = str(seen_zones.get(uid, today_str))
        try:
            age_days = (today_dt - pd.Timestamp(first_dt_str)).days
        except Exception:
            age_days = 0
        new_flags.append((not is_c) and (age_days <= 2))

    if seen_dirty:
        _bg_push_profiles(dl, profs, f"Seen {uch}")

    df_all["_is_new_zone"] = new_flags

    st.session_state.setdefault("se_sent", set())
    trig_lim = float(se.get("tg_trig", 0.5))
    for _, r in df_all[~df_all["_is_ign"]].iterrows():
        if bool(r["In_Zone"]) or (abs(float(r["Dist %"])) <= trig_lim):
            aid = f"{uch}_{r['TF']}_{r['Stock']}_{r['Proximal']}_{r['Status']}"
            if aid not in st.session_state["se_sent"]:
                st.session_state["se_sent"].add(aid); tg_send(se.get("tg_tok", ""), se.get("tg_cid", ""), build_normal_msg(se, r))

    if sel_sec != "All Sectors": df_all = df_all[df_all["_sec_raw"].str.upper() == sel_sec.upper()]

    locked_set = st.session_state[locked_uids_key]
    if not locked_set:
        df_filt = df_all.copy()
        if "new" in chosen_flts: df_filt = df_filt[df_filt["_is_new_zone"] == True]
        if "star" in chosen_flts: df_filt = df_filt[df_filt["_is_star"] == True]
        if "fresh" in chosen_flts: df_filt = df_filt[df_filt["Is_Fresh"] == True]
        if "inz" in chosen_flts: df_filt = df_filt[df_filt["In_Zone"] == True]
        st.session_state[locked_uids_key] = set(df_filt["_uid"].tolist())
    else:
        df_filt = df_all[df_all["_uid"].isin(locked_set)].copy()

    df_active, df_ignored = df_filt[~df_filt["_is_ign"]].copy(), df_filt[df_filt["_is_ign"]].copy()
    dem_df, sup_df = df_active[df_active["_d"] == 1].copy(), df_active[df_active["_d"] == -1].copy()
    active_dir = st.session_state[dir_key]
    pulse_slot.markdown(render_pulse_ring(len(dem_df), len(sup_df), active_dir), unsafe_allow_html=True)
    render_rocket_bg(len(dem_df), len(sup_df))

    render_zone_cards(dem_df if active_dir == "DEMAND" else sup_df, marks=marks, on_mark=_on_mark, on_note=_on_note, on_remove_wl=_on_remove_wl, is_ignored_sec=False, key_prefix="act")
    ign_dir_df = df_ignored[df_ignored["_d"] == (1 if active_dir == "DEMAND" else -1)].copy()
    if not ign_dir_df.empty:
        st.markdown("---")
        with st.expander(f"🚫 No Interested Zones ({len(ign_dir_df)})", expanded=False):
            render_zone_cards(ign_dir_df, marks=marks, on_mark=_on_mark, on_note=_on_note, on_remove_wl=_on_remove_wl, is_ignored_sec=True, key_prefix="ign")
