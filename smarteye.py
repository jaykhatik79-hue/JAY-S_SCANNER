import streamlit as st, pandas as pd
from se_engine import TFS, get_shared_codes, parse_pine, scan_pine
from se_view import tg_send, style_se, prep_tab

DEF_TPL = "🎯 <b>PRIJEX ({tf})</b>: <b>{stock}</b> [{sector}]\n{type} • <b>{status}</b>\nCMP: ₹{cmp} | Proximal: ₹{prox} ({dist}%)\nDistal: ₹{distal} | Leg-Out: {legout}%"

def _fmt_msg(tpl, r):
    vals = {"stock":r["Stock"],"sector":r["Sector (Wt%)"],"tf":r["TF"],"type":"🟢 DEMAND" if r["_d"]==1 else "🔴 SUPPLY","status":r["Status"],"cmp":f"{r['CMP']:.2f}","prox":f"{r['Proximal']:.2f}","distal":f"{r['Distal']:.2f}","dist":f"{r['Dist %']:+.2f}","legout":f"{r['Leg-Out %']:.2f}","watchlist":r.get("Watchlist","")}
    out = str(tpl or DEF_TPL)
    for k, v in vals.items(): out = out.replace("{" + k + "}", str(v))
    return out

def _check_acl(profs, uch, admins, dl):
    real_u = [u for u in profs if not u.startswith("_")]
    acl = profs.setdefault("_SE_ACL_", {"approved": list(admins), "pending": []})
    for a in admins:
        if a not in acl["approved"]: acl["approved"].append(a)
    if uch in admins:
        with st.expander(f"🛡️ Admin Control Panel ({len(acl['pending'])} Pending • {len(real_u)} Users)"):
            for ru in list(acl["pending"]):
                c1, c2, c3 = st.columns([2, 1, 1]); c1.write(f"👤 `{ru}`")
                if c2.button("✅ Approve", key=f"app_{ru}"):
                    acl["pending"].remove(ru); acl["approved"].append(ru); dl.push_profiles_to_github(profs, f"Approve {ru}"); st.rerun()
                if c3.button("❌ Reject", key=f"rej_{ru}"):
                    acl["pending"].remove(ru); dl.push_profiles_to_github(profs, f"Reject {ru}"); st.rerun()
            others = [u for u in real_u if u not in admins]
            if others:
                su = st.selectbox("Select Member:", others, key="adm_su")
                if st.button("🚫 Lock Access" if su in acl["approved"] else "🔓 Unlock Access", key="adm_tg"):
                    (acl["approved"].remove(su) if su in acl["approved"] else acl["approved"].append(su))
                    dl.push_profiles_to_github(profs, f"Toggle {su}"); st.rerun()
        return True
    if uch in acl["approved"]: return True
    st.markdown("### 🔒 SmartEye — Restricted Institutional Module")
    if uch in acl["pending"]: st.info("⏳ Your access request has been submitted.")
    elif st.button("🔑 Request Access to SmartEye", use_container_width=True):
        acl["pending"].append(uch); dl.push_profiles_to_github(profs, f"Req {uch}")
        for adm in admins:
            sp = profs.get(adm, {}).get("wls", {}).get("Watchlist 1", {}).get("se_prefs", {})
            tg_send(sp.get("tg_tok",""), sp.get("tg_cid",""), f"🔑 <b>PRIJEX Request:</b> <b>{uch}</b>")
        st.rerun()
    return False

def _collect_rows(scan_dmap, act, codes, se, sym_wl_map, custom_nm, dl):
    auto_secs = dl.get_auto_sectors(tuple(sorted(scan_dmap.keys()))) if hasattr(dl, "get_auto_sectors") else {}
    asecs = tuple(sorted({("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v) for v in auto_secs.values() if ("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v) in dl.ALL_IDX_NAMES}))
    lwts = dl.get_live_sector_weights(asecs) if hasattr(dl, "get_live_sector_weights") else {}
    rows = []
    for tf in act:
        p = parse_pine(codes[tf], tf)
        for sym, df_s in scan_dmap.items():
            try:
                cmp = round(float(df_s["Close"].iloc[-1]), 2)
                is_idx = 0 if sym in dl.ALL_IDX_NAMES else 1
                sb = sym if is_idx == 0 else auto_secs.get(sym, dl.ALL_SEC_MAP.get(sym, "NIFTY 500"))
                api_sb = "NIFTY FIN SERVICE" if sb in ("NIFTY PVT FIN", "NIFTY PSU FIN") else sb
                wt = 100.0 if is_idx == 0 else float(lwts.get((api_sb, sym), dl.STK_WT.get(sym, 0.0)))
                slbl = f"{sb} • INDEX" if is_idx == 0 else (f"{sb} • {wt:.2f}%" if wt > 0 else sb)
                for z in scan_pine(df_s, p):
                    px = round(z["tp"] if z["d"] == 1 else z["bt"], 2)
                    ds = round(z["bt"] if z["d"] == 1 else z["tp"], 2)
                    if (z["d"] == 1 and cmp < ds) or (z["d"] == -1 and cmp > ds): continue
                    in_z = (ds <= cmp <= px) if z["d"] == 1 else (px <= cmp <= ds)
                    dp = round((cmp - px) / px * 100.0, 2) if px > 0 else 0.0
                    stl = "🔥 In Zone" if in_z else ("⚡ Reacting" if ((z["fl"] or z["tc"] > 0) and abs(dp) <= 5.0) else ("🟢 Fresh" if z["tc"] == 0 else f"Tested ({z['tc']})"))
                    if in_z or abs(dp) <= se["prox_rng"] or ("Reacting" in stl and abs(dp) <= 5.0):
                        rows.append({"_d":z["d"],"_sec_raw":sb,"_is_idx":is_idx,"_wt":wt,"_ad":abs(dp),"Stock":sym,"Sector (Wt%)":slbl,"Watchlist":sym_wl_map.get(sym, custom_nm),"TF":tf,"Status":stl,"CMP":cmp,"Proximal":px,"Distal":ds,"Dist %":dp,"Leg-Out %":z.get("lo_pct",0.0)})
            except Exception: continue
    return rows

def render_smarteye(dmap, u_data, uch, wch, custom_nm, cwl, hide_c_cols, dl, col_colors=None):
    col_colors = col_colors or {}
    profs = st.session_state.setdefault("profiles", {})
    admins = [a.strip().lower() for a in st.secrets.get("ADMIN_USERS", st.secrets.get("ADMIN_USER", "jay khatik")).split(",") if a.strip()]
    if not _check_acl(profs, uch, admins, dl): return
    codes = get_shared_codes()
    se = u_data.setdefault("se_prefs", {"prox_rng":1.5,"tg_trig":0.5,"tg_tok":"","tg_cid":"","tg_tpl":DEF_TPL,"auto_run":True})
    with st.expander("⚙️ Alert & Custom Message Settings"):
        p1, p2, p3, p4 = st.columns([1.1, 1.1, 1.4, 1.2])
        se["prox_rng"] = p1.slider("📋 Table Proximity %:", 0.1, 10.0, float(se.get("prox_rng",1.5)), 0.1, key=f"sep_{uch}_{wch}")
        se["tg_trig"] = p2.slider("📲 Alert Trigger %:", 0.0, 3.0, float(se.get("tg_trig",0.5)), 0.05, key=f"setr_{uch}_{wch}")
        se["tg_tok"] = p3.text_input("🤖 Telegram Bot Token:", se.get("tg_tok",""), type="password", key=f"set_{uch}_{wch}")
        se["tg_cid"] = p4.text_input("💬 Telegram Chat ID:", se.get("tg_cid",""), key=f"sec_{uch}_{wch}")
        se["tg_tpl"] = st.text_area("📝 Custom Telegram Message Format:", se.get("tg_tpl", DEF_TPL), height=95, key=f"setpl_{uch}_{wch}")
        st.caption("Tags: `{stock}` `{sector}` `{tf}` `{type}` `{status}` `{cmp}` `{prox}` `{distal}` `{dist}` `{legout}` `{watchlist}`")
        c_s1, c_s2 = st.columns([1, 2])
        se["auto_run"] = c_s1.checkbox("🔔 Live Alerts On", bool(se.get("auto_run",True)), key=f"sea_{uch}_{wch}")
        if c_s2.button("💾 Save Settings & Send Preview", use_container_width=True):
            st.session_state["se_sent"] = set()
            ok, msg = dl.save_user_state(uch, wch, custom_nm, cwl, hide_c_cols, u_data)
            sample = {"_d":1,"Stock":"INFY","Sector (Wt%)":"NIFTY IT • 27.50%","TF":"1D","Status":"🔥 In Zone","CMP":1850.0,"Proximal":1855.0,"Distal":1830.0,"Dist %":-0.27,"Leg-Out %":14.5,"Watchlist":custom_nm}
            tg_send(se["tg_tok"], se["tg_cid"], "✅ <b>Preview of Your Custom Format:</b>\n\n" + _fmt_msg(se["tg_tpl"], sample))
            st.toast("✅ Saved & Preview Sent!", icon="✅") if ok else st.warning(msg)
    c0, c1, c2 = st.columns([1.4, 1.4, 1])
    scope = c0.selectbox("Scope:", ["📋 Current Watchlist", "🌐 All 10 Watchlists"], label_visibility="collapsed", key=f"sesc_{uch}")
    mode = c1.selectbox("TF:", ["All Active TFs"] + TFS, label_visibility="collapsed", key=f"setf_{uch}")
    run = c2.button("🚀 Scan Now", use_container_width=True)
    act = [t for t in (TFS if mode == "All Active TFs" else [mode]) if codes.get(t)]
    if not act: st.info("No active zone rules configured."); return
    sym_wl_map, scan_dmap = {s: custom_nm for s in cwl}, dmap
    if scope == "🌐 All 10 Watchlists":
        all_tks, sym_wl_map = [], {}
        for wk, wd in profs.get(uch, {}).get("wls", {}).items():
            for s in dl.clean_syms(wd.get("stocks", "")):
                sym_wl_map.setdefault(s, wd.get("name", wk)); all_tks.append(dl.to_yf_ticker(s))
        with st.spinner(f"Scanning {len(set(all_tks))} unique instruments across all 10 Watchlists..."):
            scan_dmap = dl.get_hist(tuple(dict.fromkeys(all_tks)))
    if not (run or se.get("auto_run", True)): return
    rows = _collect_rows(scan_dmap, act, codes, se, sym_wl_map, custom_nm, dl)
    if not rows: st.info(f"No zones within ±{se['prox_rng']}% of Proximal line."); return
    df_all = pd.DataFrame(rows).drop_duplicates(subset=["_d", "Stock", "TF", "Proximal"])
    st.session_state.setdefault("se_sent", set())
    trig_lim = float(se.get("tg_trig", 0.5))
    for _, r in df_all.iterrows():
        if ("In Zone" in str(r["Status"])) or (abs(float(r["Dist %"])) <= trig_lim):
            aid = f"{uch}_{r['TF']}_{r['Stock']}_{r['Proximal']}_{r['Status']}"
            if aid not in st.session_state["se_sent"]:
                st.session_state["se_sent"].add(aid)
                tg_send(se["tg_tok"], se["tg_cid"], _fmt_msg(se.get("tg_tpl", DEF_TPL), r))
    dem_df, dem_t = prep_tab(df_all[df_all["_d"] == 1])
    sup_df, sup_t = prep_tab(df_all[df_all["_d"] == -1])
    t_dem, t_sup = st.tabs([f"🟢 Demand Zones ({len(dem_df)})", f"🔴 Supply Zones ({len(sup_df)})"])
    with t_dem: st.dataframe(style_se(dem_df, col_colors, dem_t), use_container_width=True, height=460) if not dem_df.empty else st.info("No Demand zones near Proximal line.")
    with t_sup: st.dataframe(style_se(sup_df, col_colors, sup_t), use_container_width=True, height=460) if not sup_df.empty else st.info("No Supply zones near Proximal line.")
        
