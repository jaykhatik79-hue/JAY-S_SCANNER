import streamlit as st, json
from ds_engine import scan_all_tf
from ui_styles import style_ds_cells, get_move_bg, apply_custom_3
from sector_mindmap import render_mindmap
import data_loader as dl

st.set_page_config(page_title="JAY'S BOOSTER", page_icon="🚀", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.2rem!important;}
.hero-box{background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 50%,#0f766e 100%);padding:16px 22px;border-radius:14px;border:1px solid rgba(56,189,248,0.3);margin-bottom:14px;box-shadow:0 8px 24px rgba(0,0,0,0.25);}
.hero-title{font-size:24px;font-weight:800;color:#f8fafc;letter-spacing:0.5px;margin:0;}
.hero-sub{font-size:12px;color:#bae6fd;margin-top:3px;}
div[data-testid="stMetric"]{background:rgba(15,23,42,0.65);border:1px solid rgba(148,163,184,0.2);padding:10px 14px;border-radius:12px;}
div[data-testid="stRadio"]>div{background:rgba(15,23,42,0.5);padding:6px 12px;border-radius:12px;border:1px solid rgba(148,163,184,0.18);}
</style>
<div class="hero-box"><div class="hero-title">🚀 JAY'S BOOSTER — PRO INSTITUTIONAL SCANNER</div><div class="hero-sub">⚡ Real-Time Multi-TF Analytics • 25 NSE Sectors • Exact Free-Float Mind-Map</div></div>""", unsafe_allow_html=True)

ALL_COLS = ["Stock","Zone","TF","All Nearest Zones","Status","Score","CMP","Proximal","Distal","Dist %","Risk %","Leg Move %","Leg Pts","Pattern","Origin","Leg-Out","Vol(x)"]
WLS = [f"Watchlist {i}" for i in range(1, 11)]
DEF_WB, DEF_CC = {"D":1.0,"W":2.0,"M":5.0,"Q":10.0,"HY":15.0,"Y":20.0}, {"use":False,"stock":"#1e3a5f","chart":"#0f4c5c","price":"#2b2d42"}
if "profiles" not in st.session_state: st.session_state["profiles"] = dl.load_cloud_profiles()
profs = st.session_state["profiles"]

b1, b2 = st.sidebar.columns(2)
if b1.button("🔄 Refresh", use_container_width=True): st.cache_data.clear(); st.rerun()
save_top = b2.button("💾 Save", use_container_width=True)
uch = st.sidebar.selectbox("👤 User Profile:", list(profs.keys()))
if "wls" not in profs[uch]: profs[uch] = {"wls": {w: {"name": w, "stocks": ""} for w in WLS}}
wch = st.sidebar.selectbox("📋 Watchlist:", WLS, format_func=lambda w: f"{w}: {profs[uch]['wls'][w].get('name', w)}")
k_id, u_data = f"{uch}_{wch}", profs[uch]["wls"][wch]
custom_nm = st.sidebar.text_input("✏️ Name:", u_data.get("name", wch), key=f"nm_{k_id}")
cwl = dl.clean_syms(st.sidebar.text_area(f"{custom_nm} Stocks:", u_data.get("stocks", ""), height=90))
st.sidebar.caption(f"Unique stocks: **{len(cwl)}**")
wl = [dl.to_yf_ticker(s) for s in cwl]
saved_wb, saved_cc = u_data.get("wb", DEF_WB), u_data.get("cc", DEF_CC)

with st.sidebar.expander("🎨 Custom Colors"):
    cc_use = st.checkbox("Enable Colors", bool(saved_cc.get("use", False)), key=f"cc_use_{k_id}")
    ca, cb, cc = st.columns(3)
    cc_st, cc_ch, cc_pr = ca.color_picker("Stock", saved_cc.get("stock","#1e3a5f"), key=f"cc_stock_{k_id}"), cb.color_picker("Sector", saved_cc.get("chart","#0f4c5c"), key=f"cc_chart_{k_id}"), cc.color_picker("Price", saved_cc.get("price","#2b2d42"), key=f"cc_price_{k_id}")
with st.sidebar.expander("⬜ White Box %"):
    wb_cfg = {k: st.slider(f"{k}%:", 0.0, 50.0, float(saved_wb.get(k, dv)), 0.5, key=f"wb_{k}_{k_id}") for k, dv in DEF_WB.items()}
cd, cw, cm = st.sidebar.slider("Days", 2, 15, 3), st.sidebar.slider("Weeks", 1, 12, 2), st.sidebar.slider("Months", 1, 12, 3)
flt = st.sidebar.selectbox("Filter:", ["All", "3W Green (W0,W-1,W-2 > 0)", "2M Green (M0,M-1 > 0)", "Vol Spike >= 1.5x"])
hide_c_cols = st.sidebar.multiselect("🙈 Hide:", ["Sector", "Vol(x)", "52W High%", "-4%", "-5%", "-6%", "-7%", "-8%", "-9%", "-10%"], default=u_data.get("h_cols", []), key=f"hc_{k_id}")
with st.sidebar.expander("🛡️ Backup & Restore"):
    st.download_button("📥 Download Backup", json.dumps(st.session_state["profiles"], indent=2), "jays_backup.json", "application/json", use_container_width=True)
    up = st.file_uploader("📤 Upload Backup", type=["json"], key="restore_json")
    if up and st.button("✅ Restore", use_container_width=True):
        st.session_state["profiles"] = dl._merge_with_base(json.load(up)); dl.push_profiles_to_github(st.session_state["profiles"], "Restore"); st.rerun()

sec = st.radio("📂 Section:", [f"⭐ {uch} • {custom_nm} ({len(wl)})", "🎯 D&S Scanner", "🗺️ Sector Mind-Map"], horizontal=True)
with st.spinner(f"Loading {len(wl)} stocks..."): dmap = dl.get_hist(tuple(wl))
if not dmap: st.warning("Paste stock symbols in sidebar."); st.stop()
saved_g, saved_tfs, saved_cols = u_data.get("g", {}), u_data.get("tfs", dl.default_tf_cfgs()), [c for c in u_data.get("ds_cols", ALL_COLS) if c in ALL_COLS] or ALL_COLS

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
    if ok: st.toast(msg, icon="✅")
    else: st.warning(msg)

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
    st.dataframe(df_ds[dcols].style.apply(lambda r: apply_custom_3(r, style_ds_cells(r), cc_use, cc_st, cc_ch, cc_pr), axis=1).format(fmt), use_container_width=True, height=580)
    st.stop()

df = dl.candle_df(dmap, cd, cw, cm)
if df is None or df.empty: st.warning("No valid data loaded for these symbols."); st.stop()
if "Sector" not in df.columns: df["Sector"] = "NIFTY"
df["Sector"] = df["Sector"].fillna("NIFTY").astype(str)
if sec == "🗺️ Sector Mind-Map": render_mindmap(df); st.stop()

sec_ch = st.selectbox("🔍 Search & Filter by Real NSE Sector Index:", ["All"] + sorted(df["Sector"].unique().tolist()))
if sec_ch != "All": df = df[df["Sector"] == sec_ch]
if flt == "3W Green (W0,W-1,W-2 > 0)": df = df[(df["W0%"]>0)&(df["W-1%"]>0)&(df["W-2%"]>0)]
elif flt == "2M Green (M0,M-1 > 0)": df = df[(df["M0%"]>0)&(df["M-1%"]>0)]
elif flt == "Vol Spike >= 1.5x": df = df[df["Vol(x)"]>=1.5]

def show_t(data, sc, cols, k, w_lim=0.0):
    vc = [c for c in cols if c in data.columns and c not in hide_c_cols and not any(h in c for h in hide_c_cols if h.startswith("-"))]
    m = st.selectbox("Sort:", ["All", "🚀 Top Gainers", "🔻 Top Losers"], key=k)
    t = data.sort_values(sc, ascending=(m == "🔻 Top Losers")).head(30 if m != "All" else len(data))
    pc = [c for c in vc if "%" in c and c != "52W High%"]
    st.dataframe(t[vc].style.apply(lambda r: apply_custom_3(r, [get_move_bg(r[sc],0.0) if c in ["Stock","Price"] else (get_move_bg(r[c],w_lim) if c in pc else "") for c in r.index], cc_use, cc_st, cc_ch, cc_pr), axis=1).format(precision=2), use_container_width=True, height=550)

t1, t2, t3, t4, t5, t6 = st.tabs(["1️⃣ Daily (D0..D-10)", "2️⃣ Weekly", "3️⃣ Monthly", "4️⃣ Quarterly", "5️⃣ Half-Yr", "6️⃣ Yearly"])
b, sn = ["Stock","Sector","Price"], lambda p, n: [f"{p}0%"] + [f"{p}-{i}%" for i in range(1, n + 1)]
with t1: show_t(df, "D0%", b + sn("D", 10) + ["Vol(x)","52W High%",f"Last {cd}D%",f"Last {cw}W%",f"Last {cm}M%"], "k1", wb_cfg["D"])
with t2: show_t(df, "W0%", b + sn("W", 6), "k2", wb_cfg["W"])
with t3: show_t(df, "M0%", b + sn("M", 6), "k3", wb_cfg["M"])
with t4: show_t(df, "Q0%", b + sn("Q", 6), "k4", wb_cfg["Q"])
with t5: show_t(df, "HY0%", b + sn("HY", 6), "k5", wb_cfg["HY"])
with t6: show_t(df, "Y0%", b + sn("Y", 6), "k6", wb_cfg["Y"])
    
