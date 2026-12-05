import streamlit as st
from ds_engine import scan_all_tf
from ui_styles import style_ds_cells, get_move_bg
from data_loader import clean_syms, get_n500, default_tf_cfgs, load_cloud_profiles, save_cloud_profiles, get_hist, candle_df

st.set_page_config(page_title="JAY'S BOOSTER", page_icon="🚀", layout="wide")
st.title("🚀 JAY'S BOOSTER — STOCK RESEARCH SCANNER")
st.caption("300+ Multi-User EOD Scanner | Custom Price-% Demand & Supply Sliders + Permanent Save")

ALL_DS_COLS = ["Stock", "Chart", "Zone", "TF", "All Nearest Zones", "Status", "Score", "CMP", "Proximal", "Distal", "Dist %", "Risk %", "Leg Move %", "Leg Pts", "Pattern", "Origin", "Leg-Out", "Vol(x)"]

if "profiles" not in st.session_state:
    st.session_state["profiles"] = load_cloud_profiles()

n500, profs = get_n500(), st.session_state["profiles"]

with st.sidebar:
    b1, b2 = st.columns(2)
    if b1.button("🔄 Refresh", use_container_width=True): st.cache_data.clear(); st.rerun()
    save_top = b2.button("💾 Save", use_container_width=True)
    uch = st.selectbox("👤 Select User Profile:", list(profs.keys()))
    u_data = profs[uch]
    wlt = st.text_area("Watchlist Stocks (300+):", u_data.get("stocks", ""), height=110)
    cwl = clean_syms(wlt)
    st.caption(f"Unique stocks: **{len(cwl)}**")
    wl = [f"{s}.NS" for s in cwl]
    cd, cw, cm = st.slider("Compare Days", 2, 15, 3), st.slider("Compare Weeks", 1, 12, 2), st.slider("Compare Months", 1, 12, 3)
    flt = st.selectbox("Streak Filter:", ["All", "3W Green (W0,W-1,W-2 > 0)", "2M Green (M0,M-1 > 0)", "Vol Spike >= 1.5x"])
    hide_c_cols = st.multiselect("🙈 Hide Candle Columns:", ["Chart", "Vol(x)", "52W High%", "W-4%", "W-5%", "W-6%", "M-4%", "M-5%", "M-6%", "HY-1%", "HY-2%", "Y-2%", "Y-3%"], default=u_data.get("h_cols", []), key=f"hc_{uch}")

sec = st.radio("📂 Section:", [f"⭐ {uch} ({len(wl)})", "🏢 Nifty 500", "🎯 Demand & Supply Scanner"], horizontal=True)
if sec == "🎯 Demand & Supply Scanner":
    src = st.radio("Scan On:", [f"My Watchlist ({len(wl)})", "Nifty 500"], horizontal=True)
    tks = wl if src.startswith("My Watchlist") else n500["Ticker"].tolist()
elif sec.startswith("⭐"): tks = wl
else:
    sch = st.selectbox("Sector:", ["All"] + sorted(n500["Industry"].dropna().unique().tolist()))
    tks = n500["Ticker"].tolist() if sch == "All" else n500[n500["Industry"] == sch]["Ticker"].tolist()

with st.spinner(f"Loading full historical data for {len(tks)} stocks..."): dmap = get_hist(tuple(tks))
if not dmap: st.warning("No data loaded."); st.stop()

saved_g = u_data.get("g", {})
saved_tfs = u_data.get("tfs", default_tf_cfgs())
saved_v = u_data.get("v", {"tfv": "All Timeframes", "zf": "All", "cf": "All", "sf": "All"})
saved_cols = [c for c in u_data.get("ds_cols", ALL_DS_COLS) if c in ALL_DS_COLS] or ALL_DS_COLS
live_tfs, gcfg, vcfg, dcols = saved_tfs, saved_g, saved_v, saved_cols

if sec == "🎯 Demand & Supply Scanner":
    st.subheader("🎯 Custom Price-% Demand & Supply Engine (1 Stock = 1 Row)")
    with st.expander("🎛️ Sliders & Column Layout (Adjust & Save)", expanded=False):
        tf_tabs = st.tabs(["1Y (Yearly)", "6M (Half-Yr)", "3M (Quarter)", "1M (Monthly)", "1W (Weekly)", "1D (Daily)"])
        live_tfs = {}
        for tab, tk in zip(tf_tabs, ["1Y", "6M", "3M", "1M", "1W", "1D"]):
            with tab:
                d = saved_tfs.get(tk, default_tf_cfgs()[tk])
                c1, c2, c3, c4 = st.columns(4)
                li = c1.slider(f"{tk} Min Leg-In (%):", 0.5, 40.0, float(d["legin"]), 0.5, key=f"li_{uch}_{tk}")
                br = c2.slider(f"{tk} Max Base Rng (%):", 0.5, 25.0, float(d["b_rng"]), 0.5, key=f"br_{uch}_{tk}")
                bb = c3.slider(f"{tk} Max Base Body (%):", 30, 80, int(d["b_body"]), 5, key=f"bb_{uch}_{tk}")
                lo = c4.slider(f"{tk} Min Leg-Out (%):", 1.0, 80.0, float(d["legout"]), 1.0, key=f"lo_{uch}_{tk}")
                live_tfs[tk] = {"legin": li, "b_rng": br, "b_body": bb, "legout": lo, "max_z": 1}
        g1, g2, g3, g4, g5, g6 = st.columns(6)
        fresh_opts, ema_opts = ["100% Untested", "Allow Tested"], ["Off", "Above 20 EMA", "Above 50 EMA"]
        gcfg = {
            "max_b": g1.slider("Max Base:", 1, 4, int(saved_g.get("max_b", 3)), key=f"mb_{uch}"),
            "min_vol": g2.slider("Min Vol(x):", 0.5, 3.0, float(saved_g.get("min_vol", 1.0)), 0.1, key=f"mv_{uch}"),
            "fresh": g3.selectbox("Freshness:", fresh_opts, index=fresh_opts.index(saved_g.get("fresh", "100% Untested")), key=f"fr_{uch}"),
            "ema": g4.selectbox("EMA:", ema_opts, index=ema_opts.index(saved_g.get("ema", "Off")), key=f"em_{uch}"),
            "near": g5.slider("Near Alert%:", 1.0, 10.0, float(saved_g.get("near", 3.5)), 0.5, key=f"nr_{uch}"),
            "gap": g6.checkbox("⚡ Gap Only", value=bool(saved_g.get("gap", False)), key=f"gp_{uch}")
        }
        dcols = st.multiselect("📋 Columns Show & Order (Remove to Hide / Re-select to Order):", ALL_DS_COLS, default=saved_cols, key=f"dc_{uch}")
        if not dcols: dcols = ["Stock"]

    f1, f2, f3, f4, f5 = st.columns(5)
    tf_opts, z_opts, c_opts, s_opts = ["All Timeframes", "1Y", "6M", "3M", "1M", "1W", "1D"], ["All", "🟢 DEMAND", "🔴 SUPPLY"], ["All", "🌟 2+ TFs Active", "🔥 3 TFs Active"], ["All", "A+ (9-10/10)", "A & A+ (7-10/10)"]
    tfv = f1.selectbox("View TF:", tf_opts, index=tf_opts.index(saved_v.get("tfv", "All Timeframes")), key=f"tfv_{uch}")
    zf = f2.selectbox("Zone:", z_opts, index=z_opts.index(saved_v.get("zf", "All")), key=f"zf_{uch}")
    cf = f3.selectbox("Multi-TF:", c_opts, index=c_opts.index(saved_v.get("cf", "All")), key=f"cf_{uch}")
    sf = f4.selectbox("Score:", s_opts, index=s_opts.index(saved_v.get("sf", "All")), key=f"sf_{uch}")
    vcfg = {"tfv": tfv, "zf": zf, "cf": cf, "sf": sf}

if save_top:
    st.session_state["profiles"][uch] = {"stocks": ", ".join(cwl), "tfs": live_tfs, "g": gcfg, "v": vcfg, "ds_cols": dcols, "h_cols": hide_c_cols}
    save_cloud_profiles(st.session_state["profiles"])
    st.toast(f"✅ {uch} ki Watchlist + Sliders + Columns Save ho gaye!", icon="💾")
    st.sidebar.success(f"✅ {uch} All Settings Saved!")

if sec == "🎯 Demand & Supply Scanner":
    df_ds = scan_all_tf(dmap, live_tfs, gcfg, tf_filter=tfv, z_filter=zf)
    if df_ds.empty: st.info("No zones matched. Adjust sliders."); st.stop()
    if cf == "🌟 2+ TFs Active": df_ds = df_ds[df_ds["_tfc"] >= 2]
    elif cf == "🔥 3 TFs Active": df_ds = df_ds[df_ds["_tfc"] >= 3]
    if sf == "A+ (9-10/10)": df_ds = df_ds[df_ds["_sc"] >= 9]
    elif sf == "A & A+ (7-10/10)": df_ds = df_ds[df_ds["_sc"] >= 7]
    f5.metric("Unique Stocks", len(df_ds))

    df_ds = df_ds.sort_values(["_p", "_ad", "_tfc", "_sc"], ascending=[True, True, False, False])
    fmt_map = {k: "{:.2f}" for k in ["CMP", "Proximal", "Distal", "Dist %", "Risk %", "Leg Move %", "Leg Pts", "Vol(x)"] if k in dcols}
    sty = df_ds[dcols].style.apply(style_ds_cells, axis=1).format(fmt_map)
    st.dataframe(sty, use_container_width=True, height=580, column_config={"Chart": st.column_config.LinkColumn("Chart", display_text="📈 Dext")})
    st.stop()

df = candle_df(dmap, cd, cw, cm)
if sec == "🏢 Nifty 500": df = df.merge(n500[["Symbol", "Industry"]], left_on="Stock", right_on="Symbol", how="left").drop(columns=["Symbol"])
if flt == "3W Green (W0,W-1,W-2 > 0)": df = df[(df["W0%"] > 0) & (df["W-1%"] > 0) & (df["W-2%"] > 0)]
elif flt == "2M Green (M0,M-1 > 0)": df = df[(df["M0%"] > 0) & (df["M-1%"] > 0)]
elif flt == "Vol Spike >= 1.5x": df = df[df["Vol(x)"] >= 1.5]

def show_t(data, sc, cols, k):
    vis_cols = [c for c in cols if c not in hide_c_cols]
    m = st.selectbox("Sort:", ["All", "🚀 Top Gainers", "🔻 Top Losers"], key=k)
    t = data.sort_values(sc, ascending=(m == "🔻 Top Losers"))
    if m != "All": t = t.head(30)
    pcols = [c for c in vis_cols if "%" in c and c != "52W High%"]
    def style_candles(row):
        styles = []
        for col in row.index:
            if col in ["Stock", "Price"]: styles.append(get_move_bg(row[sc]))
            elif col in pcols: styles.append(get_move_bg(row[col]))
            else: styles.append("")
        return styles
    st.dataframe(t[vis_cols].style.apply(style_candles, axis=1).format(precision=2), use_container_width=True, height=550, column_config={"Chart": st.column_config.LinkColumn("Chart", display_text="📈 Dext")})

t1, t2, t3, t4, t5, t6, t7, t8 = st.tabs(["1️⃣ Daily", "2️⃣ Weekly(W0..W-6)", "3️⃣ Monthly(M0..M-6)", "4️⃣ W0 Focus", "5️⃣ W-1 Focus", "6️⃣ M0 Focus", "7️⃣ M-1 Focus", "8️⃣ 6M & Yearly"])
b = ["Stock", "Chart", "Price"] + (["Industry"] if "Industry" in df.columns else [])
with t1: show_t(df, "Today %", b + ["Today %", "Vol(x)", "52W High%", f"Last {cd}D%", f"Last {cw}W%", f"Last {cm}M%"], "k1")
with t2: show_t(df, "W0%", b + ["W0%", "W-1%", "W-2%", "W-3%", "W-4%", "W-5%", "W-6%"], "k2")
with t3: show_t(df, "M0%", b + ["M0%", "M-1%", "M-2%", "M-3%", "M-4%", "M-5%", "M-6%"], "k3")
with t4: show_t(df, "W0%", b + ["W0%", "W-1%", "Today %", "Vol(x)", "52W High%"], "k4")
with t5: show_t(df, "W-1%", b + ["W-1%", "W0%", "W-2%", "Vol(x)"], "k5")
with t6: show_t(df, "M0%", b + ["M0%", "M-1%", "W0%", "Vol(x)", "52W High%"], "k6")
with t7: show_t(df, "M-1%", b + ["M-1%", "M0%", "M-2%", "Vol(x)"], "k7")
with t8: show_t(df, "Y0 (1Y)%", b + ["HY0 (6M)%", "HY-1%", "HY-2%", "Y0 (1Y)%", "Y-1%", "Y-2%", "Y-3%"], "k8")
    
