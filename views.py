import streamlit as st
from ds_engine import scan_all_tf
from ui_styles import style_ds_cells, get_move_bg, apply_custom_3

ALL_COLS = ["Stock","Zone","TF","All Nearest Zones","Status","Score","CMP","Proximal","Distal","Dist %","Risk %","Leg Move %","Leg Pts","Pattern","Origin","Leg-Out","Vol(x)"]
ALL_SECTORS = ["All","NIFTY IT","NIFTY BANK","NIFTY AUTO","NIFTY PHARMA","NIFTY FMCG","NIFTY METAL","NIFTY ENERGY","NIFTY REALTY","NIFTY INFRA","NIFTY MEDIA","NIFTY PSU BANK","NIFTY PVT BANK","NIFTY FIN SERVICE","NIFTY CONSUMPTION","NIFTY HEALTHCARE","NIFTY OIL & GAS","NIFTY CHEMICALS","NIFTY DEFENCE","NIFTY COMMODITIES","NIFTY CPSE","NIFTY PSE","NIFTY MNC","NIFTY SERVICE","NIFTY CONSUMER DURABLES","NIFTY CAPITAL MARKETS"]

def render_ds_tab(dmap, u_data, k_id, dl, cc_use, cc_st, cc_ch, cc_pr):
    saved_g, saved_tfs = u_data.get("g", {}), u_data.get("tfs", dl.default_tf_cfgs())
    saved_cols = [c for c in u_data.get("ds_cols", ALL_COLS) if c in ALL_COLS] or ALL_COLS
    with st.expander("⚙️ Scanner Filters & Parameters"):
        live_tfs = {tk: {"legin":c1.slider(f"{tk} In%",0.5,40.0,float(d["legin"]),0.5,key=f"li_{k_id}_{tk}"),"b_rng":c2.slider(f"{tk} Rng%",0.5,25.0,float(d["b_rng"]),0.5,key=f"br_{k_id}_{tk}"),"b_body":c3.slider(f"{tk} Body%",30,80,int(d["b_body"]),5,key=f"bb_{k_id}_{tk}"),"legout":c4.slider(f"{tk} Out%",1.0,80.0,float(d["legout"]),1.0,key=f"lo_{k_id}_{tk}"),"max_z":1} for tab, tk in zip(st.tabs(["1Y","6M","3M","1M","1W","1D"]), ["1Y","6M","3M","1M","1W","1D"]) for d, (c1,c2,c3,c4) in [(saved_tfs.get(tk, dl.default_tf_cfgs()[tk]), tab.columns(4))]}
        g1,g2,g3,g4,g5,g6 = st.columns(6)
        gcfg = {"max_b":g1.slider("Base",1,4,int(saved_g.get("max_b",3)),key=f"mb_{k_id}"),"min_vol":g2.slider("Vol(x)",0.5,3.0,float(saved_g.get("min_vol",1.0)),0.1,key=f"mv_{k_id}"),"fresh":g3.selectbox("Fresh",["100% Untested","Allow Tested"],key=f"fr_{k_id}"),"ema":g4.selectbox("EMA",["Off","Above 20 EMA","Above 50 EMA"],key=f"em_{k_id}"),"near":g5.slider("Near%",1.0,10.0,float(saved_g.get("near",3.5)),0.5,key=f"nr_{k_id}"),"gap":g6.checkbox("Gap",bool(saved_g.get("gap",False)),key=f"gp_{k_id}")}
        f1,f2,f3,f4 = st.columns(4)
        tfv, zf, cf, sf = f1.selectbox("TF:",["All Timeframes","1Y","6M","3M","1M","1W","1D"],key=f"tfv_{k_id}"), f2.selectbox("Zone:",["All","🟢 DEMAND","🔴 SUPPLY"],key=f"zf_{k_id}"), f3.selectbox("Multi-TF:",["All","🌟 2+ TFs Active","🔥 3 TFs Active"],key=f"cf_{k_id}"), f4.selectbox("Score:",["All","A+ (9-10/10)","A & A+ (7-10/10)"],key=f"sf_{k_id}")
        dcols = st.multiselect("Visible Columns:", ALL_COLS, default=saved_cols, key=f"dc_{k_id}") or ["Stock"]
    df_ds = scan_all_tf(dmap, live_tfs, gcfg, tf_filter=tfv, z_filter=zf)
    if df_ds.empty: st.info("No zones matched."); return
    if cf == "🌟 2+ TFs Active": df_ds = df_ds[df_ds["_tfc"] >= 2]
    elif cf == "🔥 3 TFs Active": df_ds = df_ds[df_ds["_tfc"] >= 3]
    if sf == "A+ (9-10/10)": df_ds = df_ds[df_ds["_sc"] >= 9]
    elif sf == "A & A+ (7-10/10)": df_ds = df_ds[df_ds["_sc"] >= 7]
    df_ds = df_ds.sort_values(["_p","_ad","_tfc","_sc"], ascending=[True,True,False,False])
    st.dataframe(df_ds[dcols].style.apply(lambda r: apply_custom_3(r, style_ds_cells(r), cc_use, cc_st, cc_ch, cc_pr), axis=1).format({k:"{:.2f}" for k in ["CMP","Proximal","Distal","Dist %","Risk %","Leg Move %","Leg Pts","Vol(x)"] if k in dcols}), use_container_width=True, height=600)

def render_wl_tab(dmap, dl, custom_nm, k_id, hide_c_cols, wb_cfg, cd, cw, cm, cc_use, cc_st, cc_ch, cc_pr):
    df = dl.candle_df(dmap, cd, cw, cm)
    if df is None or df.empty: st.warning("No valid data loaded."); return
    df["Sector"] = df.get("Sector", "NIFTY").fillna("NIFTY").astype(str)
    sec_opts = list(dict.fromkeys(ALL_SECTORS + sorted(df["Sector"].unique().tolist())))
    st.session_state.setdefault(f"wl_sec_{k_id}", "All")
    with st.expander(f"⚙️ {custom_nm} • Sector, Trend & Sort Filters"):
        c_f1, c_f2, c_f3 = st.columns(3)
        p_wsec = c_f1.selectbox("Sector:", sec_opts, index=None, placeholder=f"Active: {st.session_state[f'wl_sec_{k_id}']}", key=f"wsec_{k_id}")
        if p_wsec: st.session_state[f"wl_sec_{k_id}"] = p_wsec
        flt = c_f2.selectbox("Trend Filter:", ["All", "3W Green (W0,W-1,W-2 > 0)", "2M Green (M0,M-1 > 0)", "Vol Spike >= 1.5x"], key=f"flt_{k_id}")
        sort_m = c_f3.selectbox("Sort Order:", ["All", "🚀 Top Gainers", "🔻 Top Losers"], key=f"srt_{k_id}")
    if st.session_state[f"wl_sec_{k_id}"] != "All": df = df[df["Sector"] == st.session_state[f"wl_sec_{k_id}"]]
    if flt == "3W Green (W0,W-1,W-2 > 0)": df = df[(df["W0%"]>0)&(df["W-1%"]>0)&(df["W-2%"]>0)]
    elif flt == "2M Green (M0,M-1 > 0)": df = df[(df["M0%"]>0)&(df["M-1%"]>0)]
    elif flt == "Vol Spike >= 1.5x": df = df[df["Vol(x)"]>=1.5]
    def show_t(data, sc, cols, w_lim=0.0):
        vc = [c for c in cols if c in data.columns and c not in hide_c_cols and not any(h in c for h in hide_c_cols if h.startswith("-"))]
        t = data.sort_values(sc, ascending=(sort_m == "🔻 Top Losers")).head(30 if sort_m != "All" else len(data))
        pc = [c for c in vc if "%" in c and c != "52W High%"]
        st.dataframe(t[vc].style.apply(lambda r: apply_custom_3(r, [get_move_bg(r[sc],0.0) if c in ["Stock","Price"] else (get_move_bg(r[c],w_lim) if c in pc else "") for c in r.index], cc_use, cc_st, cc_ch, cc_pr), axis=1).format(precision=2), use_container_width=True, height=580)
    t1, t2, t3, t4, t5, t6 = st.tabs(["1️⃣ Daily", "2️⃣ Weekly", "3️⃣ Monthly", "4️⃣ Quarterly", "5️⃣ Half-Yr", "6️⃣ Yearly"])
    b, sn = ["Stock","Sector","Price"], lambda p, n: [f"{p}0%"] + [f"{p}-{i}%" for i in range(1, n + 1)]
    with t1: show_t(df, "D0%", b + sn("D", 10) + ["Vol(x)","52W High%",f"Last {cd}D%",f"Last {cw}W%",f"Last {cm}M%"], wb_cfg["D"])
    with t2: show_t(df, "W0%", b + sn("W", 6), wb_cfg["W"])
    with t3: show_t(df, "M0%", b + sn("M", 6), wb_cfg["M"])
    with t4: show_t(df, "Q0%", b + sn("Q", 6), wb_cfg["Q"])
    with t5: show_t(df, "HY0%", b + sn("HY", 6), wb_cfg["HY"])
    with t6: show_t(df, "Y0%", b + sn("Y", 6), wb_cfg["Y"])
      
