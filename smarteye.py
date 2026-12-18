import streamlit as st, pandas as pd, requests
from se_engine import TFS, get_shared_codes, parse_pine, scan_pine

def _tg(tok, cid, msg):
    if tok and cid:
        u = "".join(map(chr,[104,116,116,112,115,58,47,47,97,112,105,46,116,101,108,101,103,114,97,109,46,111,114,103,47,98,111,116])) + f"{tok}/sendMessage"
        try: requests.post(u, json={"chat_id":cid,"text":msg,"parse_mode":"HTML"}, timeout=5)
        except Exception: pass

def _style_se(df, col_colors):
    def _row(r):
        out = []
        for c in r.index:
            bg = col_colors.get(c, "")
            if bg:
                out.append(f"background-color:{bg};color:#ffffff;font-weight:600")
            elif c == "Dist %":
                v = abs(float(r[c]))
                out.append("background-color:#065f46;color:#fff;font-weight:700" if v <= 0.5 else ("background-color:#1e3a8a;color:#fff" if v <= 1.5 else ""))
            elif c == "Leg-Out %":
                out.append("background-color:#14532d;color:#86efac;font-weight:600" if float(r[c]) >= 15.0 else "")
            else:
                out.append("")
        return out
    return df.style.apply(_row, axis=1).format({"CMP":"{:.2f}","Proximal":"{:.2f}","Distal":"{:.2f}","Dist %":"{:.2f}","Leg-Out %":"{:.2f}"})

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
    c1, c2 = st.columns([2, 1])
    mode, run = c1.selectbox("TF:", ["All Active TFs"]+TFS, label_visibility="collapsed"), c2.button("🚀 Scan Now", use_container_width=True)
    act = [t for t in (TFS if mode=="All Active TFs" else [mode]) if codes.get(t)]
    if not act: st.info("No active zone rules configured."); return
    if run or se.get("auto_run", True):
        rows = []
        for tf in act:
            p = parse_pine(codes[tf], tf)
            for sym, df_s in dmap.items():
                try:
                    cmp = round(float(df_s["Close"].iloc[-1]), 2)
                    for z in scan_pine(df_s, p):
                        px_v, ds_v = round(z["tp"] if z["d"]==1 else z["bt"], 2), round(z["bt"] if z["d"]==1 else z["tp"], 2)
                        dp = round((cmp - px_v) / px_v * 100, 2)
                        if abs(dp) <= se["prox_rng"]:
                            rows.append({"_d":z["d"],"Stock":sym,"TF":tf,"Status":"Fresh" if z["tc"]==0 else f"Tested ({z['tc']})","CMP":cmp,"Proximal":px_v,"Distal":ds_v,"Dist %":dp,"Leg-Out %":z.get("lo_pct",0.0)})
                except Exception: continue
        if not rows: st.info(f"No zones within ±{se['prox_rng']}% of Proximal line."); return
        df_all = pd.DataFrame(rows).sort_values("Dist %", key=abs)
        st.session_state.setdefault("se_sent", set())
        for _, r in df_all.iterrows():
            aid = f"{uch}_{r['TF']}_{r['Stock']}_{r['Proximal']}"
            if aid not in st.session_state["se_sent"]:
                st.session_state["se_sent"].add(aid)
                _tg(se["tg_tok"], se["tg_cid"], f"👁️ PRIJEX ({r['TF']}): {r['Stock']} {'🟢 DEMAND' if r['_d']==1 else '🔴 SUPPLY'} | CMP: ₹{r['CMP']} | Prox: ₹{r['Proximal']} | Leg-Out: {r['Leg-Out %']}%")
        dem_df, sup_df = df_all[df_all["_d"] == 1].drop(columns=["_d"]), df_all[df_all["_d"] == -1].drop(columns=["_d"])
        t_dem, t_sup = st.tabs([f"🟢 Demand Zones ({len(dem_df)})", f"🔴 Supply Zones ({len(sup_df)})"])
        with t_dem: st.dataframe(_style_se(dem_df, col_colors), use_container_width=True, height=420) if not dem_df.empty else st.info("No Demand zones near Proximal line.")
        with t_sup: st.dataframe(_style_se(sup_df, col_colors), use_container_width=True, height=420) if not sup_df.empty else st.info("No Supply zones near Proximal line.")
            
