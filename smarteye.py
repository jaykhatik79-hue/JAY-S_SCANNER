import streamlit as st
import pandas as pd
from se_engine import TFS, get_shared_codes, parse_pine, scan_pine
from se_view import tg_send, build_normal_msg, render_zone_cards, render_pulse_ring

TF_UI_MAP = [
    ("D", "1D"),
    ("W", "1W"),
    ("M", "1M"),
    ("Q", "3M"),
    ("HY", "6M"),
    ("Y", "1Y"),
]

HTF_SET = {"1M", "3M", "6M", "1Y", "M", "Q", "HY", "Y"}
TF_RANK = {"1D": 1, "D": 1, "1W": 2, "W": 2, "1M": 3, "M": 3, "3M": 4, "Q": 4, "6M": 5, "HY": 5, "1Y": 6, "Y": 6}


def _has_access(profs: dict, uch: str, admins: list, dl) -> bool:
    acl = profs.setdefault("_SE_ACL_", {"approved": list(admins), "pending": []})
    for a in admins:
        if a not in acl["approved"]:
            acl["approved"].append(a)
    if uch in admins or uch in acl["approved"]:
        return True
    st.markdown("### 🔒 SmartEye — Restricted Module")
    if uch in acl["pending"]:
        st.info("⏳ Your access request is pending Admin approval in Profile.")
    elif st.button("🔑 Request Access to SmartEye", use_container_width=True):
        acl["pending"].append(uch)
        dl.push_profiles_to_github(profs, f"Req {uch}")
        for adm in admins:
            sp = profs.get(adm, {}).get("wls", {}).get("Watchlist 1", {}).get("se_prefs", {})
            tg_send(sp.get("tg_tok", ""), sp.get("tg_cid", ""), f"🔑 <b>PRIJEX Request:</b> <b>{uch}</b>")
        st.rerun()
    return False


def _collect_rows(scan_dmap: dict, act_tfs: list, codes: dict, se: dict, sym_wl_map: dict, custom_nm: str, dl) -> list:
    auto_secs = dl.get_auto_sectors(tuple(sorted(scan_dmap.keys()))) if hasattr(dl, "get_auto_sectors") else {}
    asecs = tuple(sorted({
        ("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v)
        for v in auto_secs.values()
        if ("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v) in dl.ALL_IDX_NAMES
    }))
    lwts = dl.get_live_sector_weights(asecs) if hasattr(dl, "get_live_sector_weights") else {}

    scan_pool = list(dict.fromkeys(list(act_tfs) + [t for t in TFS if t in HTF_SET and codes.get(t)]))
    parsed_map = {tf: parse_pine(codes[tf], tf) for tf in scan_pool if codes.get(tf)}

    rows = []
    for sym, df_s in scan_dmap.items():
        try:
            cmp = round(float(df_s["Close"].iloc[-1]), 2)
            is_idx = 0 if sym in dl.ALL_IDX_NAMES else 1
            sb = sym if is_idx == 0 else auto_secs.get(sym, dl.ALL_SEC_MAP.get(sym, "NIFTY 500"))
            api_sb = "NIFTY FIN SERVICE" if sb in ("NIFTY PVT FIN", "NIFTY PSU FIN") else sb
            wt = 100.0 if is_idx == 0 else float(lwts.get((api_sb, sym), dl.STK_WT.get(sym, 0.0)))
            slbl = f"{sb} • INDEX" if is_idx == 0 else (f"{sb} • {wt:.2f}%" if wt > 0 else sb)

            sym_zones = []
            for tf, p in parsed_map.items():
                for z in scan_pine(df_s, p):
                    px = round(z["tp"] if z["d"] == 1 else z["bt"], 2)
                    ds = round(z["bt"] if z["d"] == 1 else z["tp"], 2)
                    if (z["d"] == 1 and cmp < ds) or (z["d"] == -1 and cmp > ds):
                        continue
                    in_z = (ds <= cmp <= px) if z["d"] == 1 else (px <= cmp <= ds)
                    dp = round((cmp - px) / px * 100.0, 2) if px > 0 else 0.0
                    is_reacting = bool(in_z or ((z["fl"] or z["tc"] > 0) and abs(dp) <= 5.0))
                    sym_zones.append({
                        "d": z["d"],
                        "tf": tf,
                        "px": px,
                        "ds": ds,
                        "in_z": in_z,
                        "dp": dp,
                        "tc": z["tc"],
                        "fl": z["fl"],
                        "is_reacting": is_reacting,
                        "lo_pct": z.get("lo_pct", 0.0),
                    })

            for sz in sym_zones:
                if sz["tf"] not in act_tfs:
                    continue
                htf_hits = [
                    hz["tf"] for hz in sym_zones
                    if hz["d"] == sz["d"]
                    and hz["tf"] in HTF_SET
                    and TF_RANK.get(hz["tf"], 0) >= TF_RANK.get(sz["tf"], 0)
                    and hz["is_reacting"]
                    and (hz["tf"] != sz["tf"] or hz["in_z"] or abs(hz["dp"]) <= 3.0)
                ]
                htf_hits = sorted(list(set(htf_hits)), key=lambda x: TF_RANK.get(x, 0), reverse=True)
                rtf_htf = htf_hits[0] if htf_hits else ""

                in_z = sz["in_z"]
                dp = sz["dp"]
                is_fresh = (sz["tc"] == 0 and not in_z)
                is_rtf = bool(rtf_htf)

                if in_z:
                    stl = "🔥 In Zone"
                elif is_rtf:
                    stl = f"⚡ RTF ({rtf_htf})"
                elif is_fresh:
                    stl = "🟢 Fresh"
                else:
                    stl = f"Tested ({sz['tc']})"

                if in_z or abs(dp) <= se["prox_rng"] or is_rtf:
                    rows.append({
                        "_d": sz["d"],
                        "_sec_raw": sb,
                        "_is_idx": is_idx,
                        "Sec_Wt": round(wt, 2) if wt > 0 else "",
                        "_ad": abs(dp),
                        "Stock": sym,
                        "Sector (Wt%)": slbl,
                        "Watchlist": sym_wl_map.get(sym, custom_nm),
                        "TF": sz["tf"],
                        "Status": stl,
                        "Is_Fresh": is_fresh,
                        "In_Zone": in_z,
                        "Is_RTF": is_rtf,
                        "RTF_HTF": rtf_htf,
                        "CMP": cmp,
                        "Proximal": sz["px"],
                        "Distal": sz["ds"],
                        "Dist %": dp,
                        "Leg-Out %": sz["lo_pct"],
                    })
        except Exception:
            continue
    return rows

def render_smarteye(dmap, u_data, uch, wch, custom_nm, cwl, hide_c_cols, dl, col_colors=None):
    profs = st.session_state.setdefault("profiles", {})
    admins = [
        a.strip().lower()
        for a in st.secrets.get("ADMIN_USERS", st.secrets.get("ADMIN_USER", "jay khatik")).split(",")
        if a.strip()
    ]
    if not _has_access(profs, uch, admins, dl):
        return

    codes = get_shared_codes()
    se = u_data.setdefault("se_prefs", {
        "prox_rng": 1.5,
        "tg_trig": 0.5,
        "tg_tok": "",
        "tg_cid": "",
        "tg_head": "🚨 PRIJEX Sniper Alert",
        "tg_foot": "",
        "tg_fields": ["Direction (DEMAND/SUPPLY)", "Timeframe (TF)", "Proximal Price", "Distal Price", "CMP (Current Price)", "Distance %", "Sector & Weightage"],
        "auto_run": True,
    })

    # --- ROW 1: DEMAND | SUPPLY | Special Sector | Select Watchlists ---
    r1_c1, r1_c2, r1_c3, r1_c4 = st.columns([0.95, 0.95, 1.45, 1.85])
    dir_key = f"se_dir_{uch}"
    st.session_state.setdefault(dir_key, "DEMAND")

    if r1_c1.button(
        "🟢 DEMAND",
        use_container_width=True,
        type="primary" if st.session_state[dir_key] == "DEMAND" else "secondary",
        key=f"btn_dem_{uch}",
    ):
        st.session_state[dir_key] = "DEMAND"
        st.rerun()

    if r1_c2.button(
        "🔴 SUPPLY",
        use_container_width=True,
        type="primary" if st.session_state[dir_key] == "SUPPLY" else "secondary",
        key=f"btn_sup_{uch}",
    ):
        st.session_state[dir_key] = "SUPPLY"
        st.rerun()

    all_secs = ["All Sectors"] + sorted(list(getattr(dl, "ALL_IDX_NAMES", [])))
    sel_sec = r1_c3.selectbox(
        "Special Sector",
        all_secs,
        index=0,
        label_visibility="collapsed",
        key=f"se_sec_{uch}",
    )

    user_wls = profs.get(uch, {}).get("wls", {})
    wl_keys = list(user_wls.keys()) if user_wls else [wch]
    wl_labels = {k: f"{user_wls[k].get('name', k)} ({k})" if user_wls[k].get("name", k) != k else k for k in wl_keys}
    default_wls = [wch] if wch in wl_keys else wl_keys[:1]

    sel_wls = r1_c4.multiselect(
        "Select Watchlists",
        options=wl_keys,
        default=default_wls,
        format_func=lambda k: wl_labels.get(k, k),
        placeholder="Select Watchlists (1-20)...",
        label_visibility="collapsed",
        key=f"se_wls_{uch}",
    )
    if not sel_wls:
        sel_wls = default_wls

    # --- ROW 2: TF (D W M Q HY Y) | Fresh / In-Zone / RTF | Refresh ---
    r2_left, r2_right = st.columns([2.6, 2.6])
    with r2_left:
        tf_cols = st.columns([0.55] + [1] * len(TF_UI_MAP))
        tf_cols[0].markdown("**TF**")
        act_tfs = []
        for i, (short_lbl, real_tf) in enumerate(TF_UI_MAP):
            default_chk = real_tf in ("1D", "1W", "1M")
            checked = tf_cols[i + 1].checkbox(
                short_lbl,
                value=default_chk,
                key=f"se_tf_{uch}_{real_tf}",
            )
            if checked and codes.get(real_tf):
                act_tfs.append(real_tf)

    with r2_right:
        f_c1, f_c2, f_c3 = st.columns([2.2, 0.65, 1.15])
        stat_filter = f_c1.selectbox(
            "Status Filter",
            ["All Zones", "🟢 Fresh Only", "🔥 In-Zone Only", "⚡ RTF (HTF Support)"],
            label_visibility="collapsed",
            key=f"se_stat_{uch}",
        )
        refresh_now = f_c2.button("🔄", help="Refresh Scan", use_container_width=True, key=f"se_ref_{uch}")
        pulse_slot = f_c3.empty()

    if not act_tfs:
        st.info("Select at least one active Timeframe (D, W, M, Q, HY, Y).")
        return

    # Build scan universe from selected Watchlists
    if len(sel_wls) == 1 and sel_wls[0] == wch:
        sym_wl_map = {s: custom_nm for s in cwl}
        scan_dmap = dmap
    else:
        all_tks, sym_wl_map = [], {}
        for wk in sel_wls:
            wd = user_wls.get(wk, {})
            w_name = wd.get("name", wk)
            for s in dl.clean_syms(wd.get("stocks", "")):
                sym_wl_map.setdefault(s, w_name)
                all_tks.append(dl.to_yf_ticker(s))
        uniq_tks = tuple(dict.fromkeys(all_tks))
        if not uniq_tks:
            st.info("Selected watchlists have no stocks.")
            return
        with st.spinner(f"Scanning {len(uniq_tks)} stocks across {len(sel_wls)} watchlist(s)..."):
            scan_dmap = dl.get_hist(uniq_tks)

    if refresh_now:
        st.cache_data.clear()

    rows = _collect_rows(scan_dmap, act_tfs, codes, se, sym_wl_map, custom_nm, dl)
    if not rows:
        pulse_slot.markdown(render_pulse_ring(0, 0, st.session_state[dir_key]), unsafe_allow_html=True)
        st.info(f"No zones found within ±{se['prox_rng']}% for selected filters.")
        return

    df_all = pd.DataFrame(rows).drop_duplicates(subset=["_d", "Stock", "TF", "Proximal"])

    # Background Telegram Alerts (uses settings saved in Profile)
    st.session_state.setdefault("se_sent", set())
    trig_lim = float(se.get("tg_trig", 0.5))
    for _, r in df_all.iterrows():
        if bool(r["In_Zone"]) or (abs(float(r["Dist %"])) <= trig_lim):
            aid = f"{uch}_{r['TF']}_{r['Stock']}_{r['Proximal']}_{r['Status']}"
            if aid not in st.session_state["se_sent"]:
                st.session_state["se_sent"].add(aid)
                tg_send(se.get("tg_tok", ""), se.get("tg_cid", ""), build_normal_msg(se, r))

    # Apply Special Sector Filter
    if sel_sec != "All Sectors":
        df_all = df_all[df_all["_sec_raw"].str.upper() == sel_sec.upper()]

    # Apply Fresh / In-Zone / RTF Status Filter
    if stat_filter == "🟢 Fresh Only":
        df_all = df_all[df_all["Is_Fresh"] == True]
    elif stat_filter == "🔥 In-Zone Only":
        df_all = df_all[df_all["In_Zone"] == True]
    elif stat_filter == "⚡ RTF (HTF Support)":
        df_all = df_all[df_all["Is_RTF"] == True]

    dem_df = df_all[df_all["_d"] == 1].copy()
    sup_df = df_all[df_all["_d"] == -1].copy()

    active_dir = st.session_state[dir_key]
    pulse_slot.markdown(render_pulse_ring(len(dem_df), len(sup_df), active_dir), unsafe_allow_html=True)

    show_df = dem_df if active_dir == "DEMAND" else sup_df
    render_zone_cards(show_df)

