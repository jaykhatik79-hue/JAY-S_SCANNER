import streamlit as st, json
from ds_engine import scan_all_tf
from ui_styles import style_ds_cells, get_move_bg, apply_custom_3
import data_loader as dl

st.set_page_config(page_title="JAY'S BOOSTER", page_icon="🚀", layout="wide")
st.title("🚀 JAY'S BOOSTER — STOCK RESEARCH SCANNER")
ALL_COLS = ["Stock","Chart","Zone","TF","All Nearest Zones","Status","Score","CMP","Proximal","Distal","Dist %","Risk %","Leg Move %","Leg Pts","Pattern","Origin","Leg-Out","Vol(x)"]
WLS = [f"Watchlist {i}" for i in range(1, 11)]
DEF_WB, DEF_CC = {"W":2.0,"M":5.0,"Q":10.0,"HY":15.0,"Y":20.0}, {"use":False,"stock":"#1e3a5f","chart":"#0f4c5c","price":"#2b2d42"}

if "profiles" not in st.session_state: st.session_state["profiles"] = dl.load_cloud_profiles()
n500, profs = dl.get_n500(), st.session_state["profiles"]

with st.sidebar:
    b1, b2 = st.columns(2)
    if b1.button("🔄 Refresh", use_container_width=True): st.cache_data.clear(); st.rerun()
    save_top = b2.button("💾 Save", use_container_width=True)
    uch = st.selectbox("👤 User Profile:", list(profs.keys()))
    if "wls" not in profs[uch]: profs[uch] = {"wls": {w: {"name": w, "stocks": ""} for w in WLS}}
    wch = st.selectbox("📋 Watchlist:", WLS, format_func=lambda w: f"{w}: {profs[uch]['wls'][w].get('name', w)}")
    k_id, u_data = f"{uch}_{wch}", profs[uch]["wls"][wch]
    custom_nm = st.text_input("✏️ Watchlist Name:", u_data.get("name", wch), key=f"nm_{k_id}")
    cwl = dl.clean_syms(st.text_area(f"{custom_nm} Stocks:", u_data.get("stocks", ""), height=90))
    st.caption(f"Unique stocks: **{len(cwl)}**")
    wl = [f"{s}.NS" for s in cwl]
    saved_wb, saved_cc = u_data.get("wb", DEF_WB), u_data.get("cc", DEF_CC)
    with st.expander("🎨 Custom Colors"):
        cc_use = st.checkbox("Enable Colors", bool(saved_cc.get("use", False)), key=f"cc_use_{k_id}")
        ca, cb, cc = st.columns(3)
        cc_st, cc_ch, cc_pr = ca.color_picker("Stock", saved_cc.get("stock","#1e3a5f"), key=f"cc_stock_{k_id}"), cb.color_picker("Chart", saved_cc.get("chart","#0f4c5c"), key=f"cc_chart_{k_id}"), cc.color_picker("Price", saved_cc.get("price","#2b2d42"), key=f"cc_price_{k_id}")
    with st.expander("⬜ White Box %"):
        wb_cfg = {k: st.slider(f"{k}%:", 0.0, 50.0, float(saved_wb.get(k, dv)), 0.5, key=f"wb_{k}_{k_id}") for k, dv in DEF_WB.items()}
    cd, cw, cm = st.slider("Days", 2, 15, 3), st.slider("Weeks", 1, 12, 2), st.slider("Months", 1, 12, 3)
    flt = st.selectbox("Filter:", ["All", "3W Green (W0,W-1,W-2 > 0)", "2M Green (M0,M-1 > 0)", "Vol Spike >= 1.5x"])
    hide_c_cols = st.multiselect("🙈 Hide:", ["Chart", "Vol(x)", "52W High%", "-4%", "-5%", "-6%"], default=u_data.get("h_cols", []), key=f"hc_{k_id}")
    with st.expander("🛡️ Backup & Restore"):
        st.download_button("📥 Download Backup", json.dumps(st.session_state["profiles"], indent=2), "jays_backup.json", "application/json", use_container_width=True)
        up = st.file_uploader("📤 Upload Backup", type=["json"], key="restore_json")
        if up and st.button("✅ Restore", use_container_width=True):
            st.session_state["profiles"] = dl._merge_with_base(json.load(up))
            dl.push_profiles_to_github(st.session_state["profiles"], "Restore"); st.rerun()

sec = st.radio("📂 Section:", [f"⭐ {uch} • {custom_nm} ({len(wl)})", "🏢 Nifty 500", "🎯 D&S Scanner"], horizontal=True)
if sec == "🎯 D&S Scanner":
    src = st.radio("Scan:", [f"{custom_nm} ({len(wl)})", "Nifty 500"], horizontal=True)
    tks = wl if src.startswith(custom_nm) else n500["Ticker"].tolist()
elif sec.startswith("⭐"): tks = wl
else:
    sch = st.selectbox("Sector:", ["All"] + sorted(n500["Industry"].dropna().unique().tolist()))
    tks = n500["Ticker"].tolist() if sch == "All" else n500[n500["Industry"] == sch]["Ticker"].tolist()

with st.spinner(f"Loading {len(tks)} stocks..."): dmap = dl.get_hist(tuple(tks))
if not dmap: st.warning("Paste stock symbols in sidebar."); st.stop()

saved_g, saved_tfs = u_data.get("g", {}), u_data.get("tfs", dl.default_tf_cfgs())
saved_v = u_data.get("v", {"tfv":"All Timeframes","zf":"All","cf":"All","sf":"All"})
saved_cols = [c for c in u_data.get("ds_cols", ALL_COLS) if c in ALL_COLS] or ALL_COLS

if sec == "🎯 D&S Scanner":
    with st.expander("🎛️ Sliders & Columns"):
        live_tfs = {}
        for tab, tk in zip(st.tabs(["1Y","6M","3M","1M","1W","1D"]), ["1Y","6M","3M","1M","1W","1D"]):
            with tab:
                d, (c1,c2,c3,c4) = saved_tfs.get(tk, dl.default_tf_cfgs()[tk]), st.columns(4)
                live_tfs[tk] = {"legin":c1.slider(f"{tk} In%",0.5,40.0,float(d["legin"]),0.5,key=f"li_{k_id}_{tk}"),"b_rng":c2.slider(f"{tk} Rng%",0.5,25.0,float(d["b_rng"]),0.5,key=f"br_{k_id}_{tk}"),"b_body":c3.slider(f"{tk} Body%",30,80,int(d["b_body"]),5,key=f"bb_{k_id}_{tk}"),"legout":c4.slider(f"{tk} Out%",1.0,80.0,float(d["legout"]),1.0,key=f"lo_{k_id}_{tk}"),"max_z":1}
        g1,g2,g3,g4,g5,g6 = st.columns(6)
        gcfg = {"max_b":g1.slider("Base",1,4,int(saved_g.get("max_b",3)),key=f"mb_{k_id}"),"min_vol":g2.slider("Vol(x)",0.5,3.0,float(saved_g.get("min_vol",1.0)),0.1,key=f"mv_{k_id}"),"fresh":g3.selectbox("Fresh",["100% Untested","Allow Tested"],key=f"fr_{k_id}"),"ema":g4.selectbox("EMA",["Off","Above 20 EMA","Above 50 EMA"],key=f"em_{k_id}"),"near":g5.slider("Near%",1.0,10.0,float(saved_g.get("near",3.5)),0.5,key=f"nr_{k_id}"),"gap":g6.checkbox("Gap",bool(saved_g.get("gap",False)),key=f"gp_{k_id}")}
        dcols = st.multiselect("Columns:", ALL_COLS, default=saved_cols, key=f"dc_{k_id}") or ["Stock"]
    f1,f2,f3,f4,f5 = st.columns(5)
    tfv, zf, cf, sf = f1.selectbox("TF:",["All Timeframes","1Y","6M","3M","1M","1W","1D"],key=f"tfv_{k_id}"), f2.selectbox("Zone:",["All","🟢 DEMAND","🔴 SUPPLY"],key=f"zf_{k_id}"), f3.selectbox("Multi-TF:",["All","🌟 2+ TFs Active","🔥 3 TFs Active"],key=f"cf_{k_id}"), f4.selectbox("Score:",["All","A+ (9-10/10)","A & A+ (7-10/10)"],key=f"sf_{k_id}")

if save_top:
    ok, msg = dl.save_user_state(uch, wch, custom_nm, cwl, hide_c_cols, u_data)
    st.toast(msg, icon="✅") if ok else st.warning(msg)

if sec == "🎯 D&S Scanner":
    df_ds = scan_all_tf(dmap, live_tfs, gcfg, tf_filter=tfv, z_filter=zf)
    if df_ds.empty: st.info("No zones matched."); st.stop()
    if cf == "🌟 2+ TFs Active": df_ds = df_ds[df_ds["_tfc"] >= 2]
    elif cf == "🔥 3 TFs Active": df_ds = df_ds[df_ds["_tfc"] >= 3]
    if sf == "A+ (9-10/10)": df_ds = df_ds[df_ds["_sc"] >= 9]
    elif sf == "A & A+ (7-10/10)": df_ds = df_ds[df_ds["_sc"] >= 7]
    f5.metric("Stocks", len(df_ds))
    df_ds = df_ds.sort_values(["_p","_ad","_tfc","_sc"], ascending=[True,True,False,False])
    fmt = {k:"{:.2f}" for k in ["CMP","Proximal","Distal","Dist %","Risk %","Leg Move %","Leg Pts","Vol(x)"] if k in dcols}
    st.dataframe(df_ds[dcols].style.apply(lambda r: apply_custom_3(r, style_ds_cells(r), cc_use, cc_st, cc_ch, cc_pr), axis=1).format(fmt), use_container_width=True, height=580, column_config={"Chart": st.column_config.LinkColumn("Chart", display_text="📈 Dext")})
    st.stop()

df = dl.candle_df(dmap, cd, cw, cm)
if sec == "🏢 Nifty 500": df = df.merge(n500[["Symbol","Industry"]], left_on="Stock", right_on="Symbol", how="left").drop(columns=["Symbol"])
if flt == "3W Green (W0,W-1,W-2 > 0)": df = df[(df["W0%"]>0)&(df["W-1%"]>0)&(df["W-2%"]>0)]
elif flt == "2M Green (M0,M-1 > 0)": df = df[(df["M0%"]>0)&(df["M-1%"]>0)]
elif flt == "Vol Spike >= 1.5x": df = df[df["Vol(x)"]>=1.5]

def show_t(data, sc, cols, k, w_lim=0.0):
    vc = [c for c in cols if c not in hide_c_cols and not any(h in c for h in hide_c_cols if h.startswith("-"))]
    m = st.selectbox("Sort:", ["All", "🚀 Top Gainers", "🔻 Top Losers"], key=k)
    t = data.sort_values(sc, ascending=(m == "🔻 Top Losers")).head(30 if m != "All" else len(data))
    pc = [c for c in vc if "%" in c and c != "52W High%"]
    st.dataframe(t[vc].style.apply(lambda r: apply_custom_3(r, [get_move_bg(r[sc],0.0) if c in ["Stock","Price"] else (get_move_bg(r[c],w_lim) if c in pc else "") for c in r.index], cc_use, cc_st, cc_ch, cc_pr), axis=1).format(precision=2), use_container_width=True, height=550, column_config={"Chart": st.column_config.LinkColumn("Chart", display_text="📈 Dext")})

t1, t2, t3, t4, t5, t6 = st.tabs(["1️⃣ Daily", "2️⃣ Weekly", "3️⃣ Monthly", "4️⃣ Quarterly", "5️⃣ Half-Yr", "6️⃣ Yearly"])
b, s7 = ["Stock","Chart","Price"] + (["Industry"] if "Industry" in df.columns else []), lambda p: [f"{p}0%"] + [f"{p}-{i}%" for i in range(1,7)]
with t1: show_t(df, "Today %", b + ["Today %","Vol(x)","52W High%",f"Last {cd}D%",f"Last {cw}W%",f"Last {cm}M%"], "k1")
with t2: show_t(df, "W0%", b + s7("W"), "k2", wb_cfg["W"])
with t3: show_t(df, "M0%", b + s7("M"), "k3", wb_cfg["M"])
with t4: show_t(df, "Q0%", b + s7("Q"), "k4", wb_cfg["Q"])
with t5: show_t(df, "HY0%", b + s7("HY"), "k5", wb_cfg["HY"])
with t6: show_t(df, "Y0%", b + s7("Y"), "k6", wb_cfg["Y"])
    , 7)]
with t1: show_t(df, "Today %", b + ["Today %", "Vol(x)", "52W High%", f"Last {cd}D%", f"Last {cw}W%", f"Last {cm}M%"], "k1", 0.0)
with t2: show_t(df, "W0%", b + s7("W"), "k2", wb_cfg["W"])
with t3: show_t(df, "M0%", b + s7("M"), "k3", wb_cfg["M"])
with t4: show_t(df, "Q0%", b + s7("Q"), "k4", wb_cfg["Q"])
with t5: show_t(df, "HY0%", b + s7("HY"), "k5", wb_cfg["HY"])
with t6: show_t(df, "Y0%", b + s7("Y"), "k6", wb_cfg["Y"])
