import streamlit as st, pandas as pd, requests, re, importlib

TFS = ["1D", "1W", "1M", "3M", "6M", "1Y"]
MODS = {"1D":"se_1d","1W":"se_1w","1M":"se_1m","3M":"se_3m","6M":"se_6m","1Y":"se_1y"}

def _get_shared_codes():
    out = {}
    for tf, mod_nm in MODS.items():
        try:
            m = importlib.reload(importlib.import_module(mod_nm))
            out[tf] = getattr(m, "CODE", "").strip()
        except Exception:
            out[tf] = ""
    return out

def _tg(tok, cid, msg):
    if tok and cid:
        u = "".join(map(chr,[104,116,116,112,115,58,47,47,97,112,105,46,116,101,108,101,103,114,97,109,46,111,114,103,47,98,111,116])) + f"{tok}/sendMessage"
        try:
            requests.post(u, json={"chat_id":cid,"text":msg,"parse_mode":"HTML"}, timeout=5)
        except Exception:
            pass

def _parse(code, tf):
    p = {"tf":tf,"zBound":"Body to Wick","expMark":True,"maxBase":4,"bMaxB":0.65,"maxBaseBodyPct":13.0,"bMaxATR":1.15,"loMinB":0.45,"loBodyPct":40.0,"lo2MinB":0.35,"l1ATR":0.85,"l2ATR":1.15,"minLoPct":10.0,"minLoBase":2.0,"reqLI":False,"liMinB":0.35,"liMinA":0.35,"useGaps":True,"tstMovePct":15.0,"zStat":"Only Fresh","maxDem":3,"maxSup":3}
    for k in p:
        m = re.search(rf'\b{k}\s*=\s*input(?:\.\w+)?\(\s*("[^"]+"|true|false|-?\d+(?:\.\d+)?)', code, re.I)
        if m:
            v = m.group(1).strip('"')
            p[k] = (v.lower()=="true") if isinstance(p[k],bool) else (int(float(v)) if isinstance(p[k],int) else (float(v) if isinstance(p[k],float) else v))
    return p

def _scan_pine(df_raw, p):
    idx = pd.to_datetime(df_raw.index)
    grp = idx.date if p["tf"]=="1D" else (idx.to_period("W-SUN") if p["tf"]=="1W" else (idx.year*12+idx.month if p["tf"]=="1M" else (idx.year*4+(idx.month-1)//3 if p["tf"]=="3M" else (idx.year*2+(idx.month-1)//6 if p["tf"]=="6M" else idx.year))))
    df = df_raw.groupby(grp, sort=True).agg({"Open":"first","High":"max","Low":"min","Close":"last","Volume":"sum"}).dropna()
    n = len(df)
    if n < 4:
        return []
    O, H, L, C = df["Open"].values, df["High"].values, df["Low"].values, df["Close"].values
    maxT = 999 if p["zStat"]=="All Unbroken" else (1 if p["zStat"]=="Fresh + 1 Touch" else 0)
    B, L2, zones, atr = [False]*n, [False]*n, [], 0.0
    for i in range(n):
        o0, h0, l0, c0, pc = O[i], H[i], L[i], C[i], (C[i-1] if i>0 else C[i])
        tr = (h0-l0) if i==0 else max(h0-l0, abs(h0-pc), abs(l0-pc))
        atr = tr if i==0 else ((atr*i+tr)/(i+1) if i<14 else (atr*13.0+tr)/14.0)
        bd, rg = abs(c0-o0), h0-l0
        gap = (max(0.0,o0-pc) if c0>o0 else max(0.0,pc-o0)) if i>0 else 0.0
        eff = max(rg,h0-pc,pc-l0) if (p["useGaps"] and i>0) else rg
        bMove = (bd/min(o0,c0))*100.0 if min(o0,c0)>0 else 100.0
        smallB = bMove<p["maxBaseBodyPct"] or (bMove>15.0 and rg>0 and bd/rg<=0.35)
        B[i] = rg>0 and smallB and bd/rg<=p["bMaxB"] and (rg<=atr*(p["bMaxATR"]+0.2) or (i+1<n and (C[i+1]<O[i+1] or bd/rg<=0.50)))
        bd_g = (bd+gap) if p["useGaps"] else bd
        is1 = eff>0 and bd_g/eff>=p["loMinB"] and eff>=atr*p["l1ATR"]
        L2[i] = eff>0 and bd_g/eff>=p["lo2MinB"] and eff>=atr*0.5
        rev = i>0 and smallB and ((c0<o0 and C[i-1]>O[i-1]) or (c0>o0 and C[i-1]<O[i-1])) and bd>=abs(C[i-1]-O[i-1])
        m2 = (max(max(h0,H[i-1])-min(l0,L[i-1]), max(h0-C[i-2],C[i-2]-l0)) if p["useGaps"] else max(h0,H[i-1])-min(l0,L[i-1])) if i>2 else 0.0
        sdir = i>1 and ((c0>o0 and C[i-1]>O[i-1]) or (c0<o0 and C[i-1]<O[i-1]))
        lo = 1 if (is1 and i>0 and (B[i-1] or rev)) else (2 if (i>2 and L2[i] and L2[i-1] and B[i-2] and sdir and m2>=atr*p["l2ATR"]) else 0)
        if lo>0:
            loBd = bd_g if lo==1 else bd_g+abs(C[i-1]-O[i-1])
            loRg = eff if lo==1 else eff+(H[i-1]-L[i-1])
            loRef = (min(min(o0,c0),pc) if (p["useGaps"] and i>0) else min(o0,c0)) if lo==1 else min(min(o0,c0),min(O[i-1],C[i-1]))
            if loRg<=0 or loBd/loRg*100.0<p["loBodyPct"] or loRef<=0 or loBd/loRef*100.0<p["minLoPct"]:
                lo = 0
        for j in range(len(zones)-1,-1,-1):
            z = zones[j]
            if i>z["en"]:
                d, tc, tp, bt, fl = z["d"], z["tc"], z["tp"], z["bt"], z["fl"]
                hit = (d==1 and h0>=bt*(1.0+p["tstMovePct"]/100.0)) or (d==-1 and l0<=tp*(1.0-p["tstMovePct"]/100.0))
                if (d==1 and l0<=tp and l0>=bt) or (d==-1 and h0>=bt and h0<=tp):
                    fl = True
                    if (d==1 and c0>o0 and hit) or (d==-1 and c0<o0 and hit):
                        tc += 1
                        fl = False
                elif fl and hit:
                    tc += 1
                    fl = False
                z["tc"], z["fl"] = tc, fl
                if (d==1 and l0<bt) or (d==-1 and h0>tp) or tc>maxT:
                    zones.pop(j)
        if lo>0 and i>3 and i<n-1:
            bc = sum(1 for k in range(p["maxBase"]) if i-lo-k>=0 and (B[i-lo-k] or (k==0 and lo==1 and rev)))
            li = i-lo-bc
            okLI = (not p["reqLI"]) or (li>=0 and (H[li]-L[li])>0 and abs(C[li]-O[li])/(H[li]-L[li])>=p["liMinB"] and (H[li]-L[li])>=atr*p["liMinA"])
            if bc>=1 and okLI:
                q = i-lo
                aH, aL = max(H[q-k] for k in range(bc)), min(L[q-k] for k in range(bc))
                if c0>o0 and q-bc>=0 and H[q-bc]>L[q-bc] and abs(C[q-bc]-O[q-bc])/(H[q-bc]-L[q-bc])<=p["bMaxB"]:
                    aL = min(aL, L[q-bc])
                if (eff if lo==1 else m2) >= abs(C[q]-O[q])*p["minLoBase"]:
                    d, bH, bL, bBH, bBL = (1 if c0>o0 else -1), H[q], L[q], max(O[q],C[q]), min(O[q],C[q])
                    wtw = p["zBound"]=="Wick to Wick" or (p["zBound"]=="Auto" and ((bH-bBH>(bBH-bBL)*1.15) if d==1 else (bBL-bL>(bBH-bBL)*1.15)))
                    zTp = (bH if wtw else bBH) if d==1 else (max(aH, max(h0,H[i-1]) if lo==2 else h0) if p["expMark"] else bH)
                    zBt = (min(aL, min(l0,L[i-1]) if lo==2 else l0) if p["expMark"] else bL) if d==1 else (bL if wtw else bBL)
                    itc = 1 if (lo==2 and ((d==1 and l0<=zTp and l0>=zBt) or (d==-1 and h0>=zBt and h0<=zTp))) else 0
                    if itc<=maxT:
                        zones.insert(0, {"d":d,"tp":zTp,"bt":zBt,"en":i-(lo-1),"tc":itc,"fl":False})
    out, dc, sc = [], 0, 0
    for z in zones:
        if z["d"]==1 and dc<p["maxDem"]:
            dc += 1
            out.append(z)
        elif z["d"]==-1 and sc<p["maxSup"]:
            sc += 1
            out.append(z)
    return out
    def render_smarteye(dmap, u_data, uch, wch, custom_nm, cwl, hide_c_cols, dl):
    profs = st.session_state.setdefault("profiles", {})
    real_users = [u for u in profs.keys() if not u.startswith("_")]
    admins = [a.strip().lower() for a in st.secrets.get("ADMIN_USERS", st.secrets.get("ADMIN_USER", "jay khatik")).split(",") if a.strip()]
    acl = profs.setdefault("_SE_ACL_", {"approved": list(admins), "pending": []})
    for a in admins:
        if a not in acl["approved"]:
            acl["approved"].append(a)
    is_admin = (uch in admins)
    if not is_admin and uch not in acl["approved"]:
        st.markdown("### 🔒 SmartEye — Restricted Institutional Module")
        if uch in acl["pending"]:
            st.info("⏳ Your access request has been submitted to the administrator.")
        else:
            st.warning("This institutional scanner is restricted to authorized members.")
            if st.button("🔑 Request Access to SmartEye", use_container_width=True):
                acl["pending"].append(uch)
                dl.push_profiles_to_github(profs, f"Access Request: {uch}")
                for adm in admins:
                    adm_se = profs.get(adm, {}).get("wls", {}).get("Watchlist 1", {}).get("se_prefs", {})
                    _tg(adm_se.get("tg_tok",""), adm_se.get("tg_cid",""), f"🔑 <b>PRIJEX — Access Request</b>\n👤 Member: <b>{uch}</b> requested SmartEye access.")
                st.rerun()
        return
    if is_admin:
        with st.expander(f"🛡️ Admin Control Panel ({len(acl['pending'])} Pending • {len(real_users)} Total Users)"):
            for ru in list(acl["pending"]):
                c1, c2, c3 = st.columns([2, 1, 1])
                c1.write(f"👤 `{ru}`")
                if c2.button("✅ Approve", key=f"app_{ru}"):
                    acl["pending"].remove(ru)
                    acl["approved"].append(ru)
                    dl.push_profiles_to_github(profs, f"Approve {ru}")
                    st.rerun()
                if c3.button("❌ Reject", key=f"rej_{ru}"):
                    acl["pending"].remove(ru)
                    dl.push_profiles_to_github(profs, f"Reject {ru}")
                    st.rerun()
            others = [u for u in real_users if u not in admins]
            if others:
                sel_u = st.selectbox("Select Member:", others, key="adm_sel_u")
                has_acc = sel_u in acl["approved"]
                if st.button("🚫 Lock Access" if has_acc else "🔓 Unlock Access", key="adm_tog"):
                    if has_acc:
                        acl["approved"].remove(sel_u)
                    else:
                        acl["approved"].append(sel_u)
                    dl.push_profiles_to_github(profs, f"Toggle {sel_u}")
                    st.rerun()
    codes = _get_shared_codes()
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
    mode = c1.selectbox("TF:", ["All Active TFs"]+TFS, label_visibility="collapsed")
    run = c2.button("🚀 Scan Now", use_container_width=True)
    act = [t for t in (TFS if mode=="All Active TFs" else [mode]) if codes.get(t)]
    if not act:
        st.info("No active zone rules configured.")
        return
    if run or se.get("auto_run", True):
        rows = []
        for tf in act:
            p = _parse(codes[tf], tf)
            for sym, df_s in dmap.items():
                try:
                    cmp = round(float(df_s["Close"].iloc[-1]), 2)
                    for z in _scan_pine(df_s, p):
                        px_v = round(z["tp"] if z["d"]==1 else z["bt"], 2)
                        ds_v = round(z["bt"] if z["d"]==1 else z["tp"], 2)
                        dp = round((cmp - px_v) / px_v * 100, 2)
                        if abs(dp) <= se["prox_rng"]:
                            rows.append({"_d":z["d"],"Stock":sym,"TF":tf,"Status":"Fresh" if z["tc"]==0 else f"Tested ({z['tc']})","CMP":cmp,"Proximal":px_v,"Distal":ds_v,"Dist %":dp})
                except Exception:
                    continue
        if not rows:
            st.info(f"No zones within ±{se['prox_rng']}% of Proximal line.")
            return
        df_all = pd.DataFrame(rows).sort_values("Dist %", key=abs)
        st.session_state.setdefault("se_sent", set())
        for _, r in df_all.iterrows():
            aid = f"{uch}_{r['TF']}_{r['Stock']}_{r['Proximal']}"
            if aid not in st.session_state["se_sent"]:
                st.session_state["se_sent"].add(aid)
                _tg(se["tg_tok"], se["tg_cid"], f"👁️ PRIJEX ({r['TF']}): {r['Stock']} {'🟢 DEMAND' if r['_d']==1 else '🔴 SUPPLY'} | CMP: ₹{r['CMP']} | Prox: ₹{r['Proximal']}")
        dem_df = df_all[df_all["_d"] == 1].drop(columns=["_d"])
        sup_df = df_all[df_all["_d"] == -1].drop(columns=["_d"])
        t_dem, t_sup = st.tabs([f"🟢 Demand Zones ({len(dem_df)})", f"🔴 Supply Zones ({len(sup_df)})"])
        with t_dem:
            st.dataframe(dem_df, use_container_width=True, height=420) if not dem_df.empty else st.info("No Demand zones near Proximal line.")
        with t_sup:
            st.dataframe(sup_df, use_container_width=True, height=420) if not sup_df.empty else st.info("No Supply zones near Proximal line.")
               
