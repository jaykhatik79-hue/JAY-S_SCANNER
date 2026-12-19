import streamlit as st, pandas as pd, requests
from se_engine import TFS, get_shared_codes, parse_pine, scan_pine

GRP_TINTS = [
    ("rgba(56, 189, 248, 0.16)", "#e0f2fe"),
    ("rgba(167, 139, 250, 0.16)", "#ede9fe"),
    ("rgba(52, 211, 153, 0.16)", "#d1fae5"),
    ("rgba(251, 191, 36, 0.16)", "#fef3c7"),
    ("rgba(244, 114, 182, 0.16)", "#fce7f3"),
    ("rgba(96, 165, 250, 0.16)", "#dbeafe"),
    ("rgba(251, 146, 60, 0.16)", "#ffedd5"),
    ("rgba(45, 212, 191, 0.16)", "#ccfbf1"),
]

def _tg(tok, cid, msg):
    if tok and cid:
        u = "".join(map(chr,[104,116,116,112,115,58,47,47,97,112,105,46,116,101,108,101,103,114,97,109,46,111,114,103,47,98,111,116])) + f"{tok}/sendMessage"
        try: requests.post(u, json={"chat_id":cid,"text":msg,"parse_mode":"HTML"}, timeout=5)
        except Exception: pass

def _style_se(df, col_colors, sec_tint_map):
    def _row(r):
        out = []
        sec_key = str(r.get("_sec_raw", ""))
        tint = sec_tint_map.get(sec_key)
        for c in r.index:
            if c == "_sec_raw": continue
            bg = col_colors.get(c, "")
            if bg:
                out.append(f"background-color:{bg};color:#ffffff;font-weight:600")
            elif c in ("Stock", "Sector (Wt%)") and tint:
                out.append(f"background-color:{tint[0]};color:{tint[1]};font-weight:600")
            elif c == "Status":
                sv = str(r[c])
                if "In Zone" in sv: out.append("background-color:#9a3412;color:#ffedd5;font-weight:700")
                elif "Reacting" in sv: out.append("background-color:#854d0e;color:#fef08a;font-weight:700")
                elif "Fresh" in sv: out.append("background-color:#065f46;color:#d1fae5;font-weight:700")
                else: out.append("")
            elif c == "Dist %":
                v = abs(float(r[c]))
                out.append("background-color:#065f46;color:#fff;font-weight:700" if v <= 0.5 else ("background-color:#1e3a8a;color:#fff" if v <= 1.5 else ""))
            elif c == "Leg-Out %":
                out.append("background-color:#14532d;color:#86efac;font-weight:600" if float(r[c]) >= 15.0 else "")
            else:
                out.append("")
        return out
    disp_df = df.drop(columns=["_sec_raw"], errors="ignore")
    return disp_df.style.apply(lambda r: _row(df.loc[r.name]), axis=1).format({"CMP":"{:.2f}","Proximal":"{:.2f}","Distal":"{:.2f}","Dist %":"{:.2f}","Leg-Out %":"{:.2f}"})

def render_smarteye(dmap, u_data, uch, wch, custom_nm, cwl, hide_c_cols, dl, col_colors=None):
    col_colors = col_colors or {}
    profs = st.session_state.setdefault("profiles", {})
    real_users = [u for u in profs.keys() if not u.startswith("_")]
    admins = [a.strip().lower() for a in st.secrets.get("ADMIN_USERS", st.secrets.get("ADMIN_USER", "jay khatik")).split(",") if a.strip()]
    acl = profs.setdefault("_SE_ACL_", {"approved": list(admins), "pending": []})
    for a in admins:
        if a not in acl["approved"]: acl["approved"].append(a)
    is_admin = (uch in admins)
    if not is_admin and uch not in acl["approved"]:
        st.markdown("### 🔒 SmartEye — Restricted Institutional Module")
        if uch in acl["pending"]: st.info("⏳ Your access request has been submitted to the administrator.")
        else:
            st.warning("This institutional scanner is restricted to authorized members.")
            if st.button("🔑 Request Access to SmartEye", use_container_width=True):
                acl["pending"].append(uch); dl.push_profiles_to_github(profs, f"Access Request: {uch}")
                for adm in admins:
                    adm_se = profs.get(adm, {}).get("wls", {}).get("Watchlist 1", {}).get("se_prefs", {})
                    _tg(adm_se.get("tg_tok",""), adm_se.get("tg_cid",""), f"🔑 <b>PRIJEX — Access Request</b>\n👤 Member: <b>{uch}</b> requested SmartEye access.")
                st.rerun()
        return
    if is_admin:
        with st.expander(f"🛡️ Admin Control Panel ({len(acl['pending'])} Pending • {len(real_users)} Total Users)"):
            for ru in list(acl["pending"]):
                c1, c2, c3 = st.columns([2, 1, 1]); c1.write(f"👤 `{ru}`")
                if c2.button("✅ Approve", key=f"app_{ru}"): acl["pending"].remove(ru); acl["approved"].append(ru); dl.push_profiles_to_github(profs, f"Approve {ru}"); st.rerun()
                if c3.button("❌ Reject", key=f"rej_{ru}"): acl["pending"].remove(ru); dl.push_profiles_to_github(profs, f"Reject {ru}"); st.rerun()
            others = [u for u in real_users if u not in admins]
            if others:
                sel_u = st.selectbox("Select Member:", others, key="adm_sel_u"); has_acc = sel_u in acl["approved"]
                if st.button("🚫 Lock Access" if has_acc else "🔓 Unlock Access", key="adm_tog"):
                    (acl["approved"].remove(sel_u) if has_acc else acl["approved"].append(sel_u)); dl.push_profiles_to_github(profs, f"Toggle {sel_u}"); st.rerun()
                        codes = get_shared_codes()
    se = u_data.setdefault("se_prefs", {"prox_rng":1.5,"tg_tok":"","tg_cid":"","auto_run":True})
    with st.expander("⚙️ Alert & Notification Settings"):
        p1, p2, p3, p4 = st.columns([1.2, 1.5, 1.2, 1])
        se["prox_rng"] = p1.slider("🎯 Proximity %:", 0.1, 10.0, float(se.get("prox_rng",1.5)), 0.1, key=f"sep_{uch}_{wch}")
        se["tg_tok"] = p2.text_input("🤖 Telegram Bot Token:", se.get("tg_tok",""), type="password", key=f"set_{uch}_{wch}")
        se["tg_cid"] = p3.text_input("💬 Telegram Chat ID:", se.get("tg_cid",""), key=f"sec_{uch}_{wch}")
        se["auto_run"] = p4.checkbox("🔔 Live Notifications", bool(se.get("auto_run",True)), key=f"sea_{uch}_{wch}")
        if st.button("💾 Save Settings", use_container_width=True):
            ok, msg = dl.save_user_state(uch, wch, custom_nm, cwl, hide_c_cols, u_data)
            st.toast("✅ Settings Saved!", icon="✅") if ok else st.warning(msg)

    c0, c1, c2 = st.columns([1.4, 1.4, 1])
    scope = c0.selectbox("Scope:", ["📋 Current Watchlist", "🌐 All 10 Watchlists"], label_visibility="collapsed", key=f"sesc_{uch}")
    mode = c1.selectbox("TF:", ["All Active TFs"]+TFS, label_visibility="collapsed", key=f"setf_{uch}")
    run = c2.button("🚀 Scan Now", use_container_width=True)

    act = [t for t in (TFS if mode=="All Active TFs" else [mode]) if codes.get(t)]
    if not act: st.info("No active zone rules configured."); return

    sym_wl_map = {s: custom_nm for s in cwl}
    scan_dmap = dmap
    if scope == "🌐 All 10 Watchlists":
        all_tks, sym_wl_map = [], {}
        for wk, wd in profs.get(uch, {}).get("wls", {}).items():
            wnm = wd.get("name", wk)
            for s in dl.clean_syms(wd.get("stocks", "")):
                sym_wl_map.setdefault(s, wnm)
                all_tks.append(dl.to_yf_ticker(s))
        all_tks = list(dict.fromkeys(all_tks))
        with st.spinner(f"Scanning {len(all_tks)} instruments across all 10 Watchlists..."):
            scan_dmap = dl.get_hist(tuple(all_tks))

    if run or se.get("auto_run", True):
        active_secs = tuple(sorted({(sym if sym in dl.ALL_IDX_NAMES else dl.STK_SEC.get(sym, "")) for sym in scan_dmap.keys() if (sym in dl.ALL_IDX_NAMES or sym in dl.STK_SEC)}))
        live_wts = dl.get_live_sector_weights(active_secs) if hasattr(dl, "get_live_sector_weights") else {}
        rows = []
        for tf in act:
            p = parse_pine(codes[tf], tf)
            for sym, df_s in scan_dmap.items():
                try:
                    cmp = round(float(df_s["Close"].iloc[-1]), 2)
                    is_idx = 0 if sym in dl.ALL_IDX_NAMES else 1
                    sec_base = sym if is_idx == 0 else dl.STK_SEC.get(sym, "OTHER")
                    wt_val = 100.0 if is_idx == 0 else float(live_wts.get((sec_base, sym), dl.STK_WT.get(sym, 0.0)))
                    sec_lbl = f"{sec_base} • INDEX" if is_idx == 0 else (f"{sec_base} • {wt_val:.2f}%" if wt_val > 0 else sec_base)
                    for z in scan_pine(df_s, p):
                        px_v, ds_v = round(z["tp"] if z["d"]==1 else z["bt"], 2), round(z["bt"] if z["d"]==1 else z["tp"], 2)
                        dp = round((cmp - px_v) / px_v * 100, 2)
                        st_lbl = z.get("status", "🟢 Fresh")
                        if abs(dp) <= se["prox_rng"] or "In Zone" in st_lbl or ("Reacting" in st_lbl and abs(dp) <= 5.0):
                            rows.append({"_d":z["d"],"_sec_raw":sec_base,"_is_idx":is_idx,"_wt":wt_val,"_ad":abs(dp),"Stock":sym,"Sector (Wt%)":sec_lbl,"Watchlist":sym_wl_map.get(sym, custom_nm),"TF":tf,"Status":st_lbl,"CMP":cmp,"Proximal":px_v,"Distal":ds_v,"Dist %":dp,"Leg-Out %":z.get("lo_pct",0.0)})
                except Exception: continue
        if not rows: st.info(f"No zones within ±{se['prox_rng']}% of Proximal line."); return
        df_all = pd.DataFrame(rows)
        st.session_state.setdefault("se_sent", set())
        for _, r in df_all.iterrows():
            aid = f"{uch}_{r['TF']}_{r['Stock']}_{r['Proximal']}_{r['Status']}"
            if aid not in st.session_state["se_sent"]:
                st.session_state["se_sent"].add(aid)
                _tg(se["tg_tok"], se["tg_cid"], f"👁️ PRIJEX ({r['TF']}): {r['Stock']} [{r['Sector (Wt%)']}] {'🟢 DEMAND' if r['_d']==1 else '🔴 SUPPLY'} ({r['Status']}) | CMP: ₹{r['CMP']} | Prox: ₹{r['Proximal']} | Leg-Out: {r['Leg-Out %']}%")
        def _prep_tab(sub):
            if sub.empty: return sub, {}
            sec_cnts = sub["_sec_raw"].value_counts().to_dict()
            sub = sub.copy()
            sub["_grp_cnt"] = sub["_sec_raw"].map(lambda s: sec_cnts.get(s, 1) if s != "OTHER" else 0)
            grouped_secs = [s for s, c in sec_cnts.items() if s != "OTHER" and c >= 2]
            tint_map = {s: GRP_TINTS[i % len(GRP_TINTS)] for i, s in enumerate(grouped_secs)}
            sub["Sector (Wt%)"] = sub.apply(lambda r: f"{r['Sector (Wt%)']} ({r['_grp_cnt']}x)" if r["_grp_cnt"] >= 2 else r["Sector (Wt%)"], axis=1)
            sub = sub.sort_values(["_grp_cnt","_sec_raw","_is_idx","_wt","_ad"], ascending=[False,True,True,False,True]).reset_index(drop=True)
            cols = ["Stock","Sector (Wt%)","TF","Status","CMP","Proximal","Distal","Dist %","Leg-Out %","Watchlist","_sec_raw"]
            return sub[cols], tint_map
        dem_df, dem_tints = _prep_tab(df_all[df_all["_d"] == 1])
        sup_df, sup_tints = _prep_tab(df_all[df_all["_d"] == -1])
        t_dem, t_sup = st.tabs([f"🟢 Demand Zones ({len(dem_df)})", f"🔴 Supply Zones ({len(sup_df)})"])
        with t_dem: st.dataframe(_style_se(dem_df, col_colors, dem_tints), use_container_width=True, height=460) if not dem_df.empty else st.info("No Demand zones near Proximal line.")
        with t_sup: st.dataframe(_style_se(sup_df, col_colors, sup_tints), use_container_width=True, height=460) if not sup_df.empty else st.info("No Supply zones near Proximal line.")
        
