import streamlit as st
from ds_engine import scan_all_tf
from ui_styles import style_ds_cells
from data_loader import clean_syms, get_n500, default_tf_cfgs, load_cloud_profiles, save_cloud_profiles, get_hist, candle_df

st.set_page_config(page_title="JAY'S SCANNER", page_icon="📈", layout="wide")
st.title("📈 JAY'S STOCK RESEARCH SCANNER")
st.caption("300+ Multi-User EOD Scanner | Custom Price-% Demand & Supply Sliders + Permanent Save")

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

saved_g, saved_tfs = u_data.get("g", {}), u_data.get("tfs", default_tf_cfgs())
live_tfs, gcfg = saved_tfs, saved_g

if sec == "🎯 Demand & Supply Scanner":
    st.subheader("🎯 Custom Price-% Demand & Supply Engine (Adjust & Save)")
    with st.expander("🎛️ Har Timeframe Ke Leg-In, Base, Leg-Out & Nearest Zones Sliders", expanded=True):
        tf_tabs = st.tabs(["1Y (Yearly)", "6M (Half-Yr)", "3M (Quarter)", "1M (Monthly)", "1W (Weekly)", "1D (Daily)"])
        live_tfs = {}
        for tab, tk in zip(tf_tabs, ["1Y", "6M", "3M", "1M", "1W", "1D"]):
            with tab:
                d = saved_tfs.get(tk, default_tf_cfgs()[tk])
                c1, c2, c3, c4, c5 = st.columns(5)
                li = c1.slider(f"{tk} Min Leg-In (%):", 0.5, 40.0, float(d["legin"]), 0.5, key=f"li_{tk}")
                br = c2.slider(f"{tk} Max Base Rng (%):", 0.5, 25.0, float(d["b_rng"]), 0.5, key=f"br_{tk}")
                bb = c3.slider(f"{tk} Max Base Body (%):", 30, 80, int(d["b_body"]), 5, key=f"bb_{tk}")
                lo = c4.slider(f"{tk} Min Leg-Out (%):", 1.0, 80.0, float(d["legout"]), 1.0, key=f"lo_{tk}")
                mz = c5.selectbox(f"{tk} Max Zones:", [1, 2, 3, 0], index=[1, 2, 3, 0].index(int(d.get("max_z", 1))), format_func=lambda x: "All" if x == 0 else f"Top {x}", key=f"mz_{tk}")
                live_tfs[tk] = {"legin": li, "b_rng": br, "b_body": bb, "legout": lo, "max_z": mz}
        g1, g2, g3, g4, g5, g6 = st.columns(6)
        fresh_opts, ema_opts = ["100% Untested", "Allow Tested"], ["Off", "Above 20 EMA", "Above 50 EMA"]
        gcfg = {"max_b": g1.slider("Max Base:", 1, 4, int(saved_g.get("max_b", 3))), "min_vol": g2.slider("Min Vol(x):", 0.5, 3.0, float(saved_g.get("min_vol", 1.0)), 0.1), "fresh": g3.selectbox("Freshness:", fresh_opts, index=fresh_opts.index(saved_g.get("fresh", "100% Untested"))), "ema": g4.selectbox("EMA:", ema_opts, index=ema_opts.index(saved_g.get("ema", "Off"))), "near": g5.slider("Near Alert%:", 1.0, 10.0, float(saved_g.get("near", 3.5)), 0.5), "gap": g6.checkbox("⚡ Gap Only", value=bool(saved_g.get("gap", False)))}

if save_top:
    st.session_state["profiles"][uch].update({"stocks": ", ".join(cwl), "tfs": live_tfs, "g": gcfg})
    ok, msg = save_cloud_profiles(st.session_state["profiles"])
    st.sidebar.success(f"✅ {uch} saved permanently!") if ok else st.sidebar.error(f"Error: {msg}")

if sec == "🎯 Demand & Supply Scanner":
    df_ds = scan_all_tf(dmap, live_tfs, gcfg)
    if df_ds.empty: st.info("No zones matched. Adjust sliders."); st.stop()
    f1, f2, f3, f4, f5 = st.columns(5)
    tfv, zf, cf, sf = f1.selectbox("View TF:", ["All Timeframes", "1Y", "6M", "3M", "1M", "1W", "1D"]), f2.selectbox("Zone:", ["All", "🟢 DEMAND", "🔴 SUPPLY"]), f3.selectbox("Alignment:", ["All", "🌟 2+ TFs Aligned", "🔥 3+ TFs Aligned"]), f4.selectbox("Score:", ["All", "A+ (9-10/10)", "A & A+ (7-10/10)"])
    if tfv != "All Timeframes": df_ds = df_ds[df_ds["TF"] == tfv]
    if zf != "All": df_ds = df_ds[df_ds["Zone"] == zf]
    if cf == "🌟 2+ TFs Aligned": df_ds = df_ds[df_ds["_tfc"] >= 2]
    elif cf == "🔥 3+ TFs Aligned": df_ds = df_ds[df_ds["_tfc"] >= 3]
    if sf == "A+ (9-10/10)": df_ds = df_ds[df_ds["_sc"] >= 9]
    elif sf == "A & A+ (7-10/10)": df_ds = df_ds[df_ds["_sc"] >= 7]
    f5.metric("Zones Found", len(df_ds))
    df_ds = df_ds.sort_values(["_p", "_ad", "_tfc", "_sc"], ascending=[True, True, False, False])
    dcols = ["Stock", "Chart", "Zone", "TF", "Aligned TFs", "Status", "Score", "CMP", "Proximal", "Distal", "Dist %", "Risk %", "Leg Move %", "Leg Pts", "Pattern", "Origin", "Leg-Out", "Vol(x)"]
    sty = df_ds[dcols].style.apply(style_ds_cells, axis=1).format({"CMP": "{:.2f}", "Proximal": "{:.2f}", "Distal": "{:.2f}", "Dist %": "{:.2f}", "Risk %": "{:.2f}", "Leg Move %": "{:.2f}", "Leg Pts": "{:.2f}", "Vol(x)": "{:.2f}"})
    st.dataframe(sty, use_container_width=True, height=580, column_config={"Chart": st.column_config.LinkColumn("Chart", display_text="📈 Dext")})
    st.stop()

df = candle_df(dmap, cd, cw, cm)
if sec == "🏢 Nifty 500": df = df.merge(n500[["Symbol", "Industry"]], left_on="Stock", right_on="Symbol", how="left").drop(columns=["Symbol"])
if flt == "3W Green (W0,W-1,W-2 > 0)": df = df[(df["W0%"] > 0) & (df["W-1%"] > 0) & (df["W-2%"] > 0)]
elif flt == "2M Green (M0,M-1 > 0)": df = df[(df["M0%"] > 0) & (df["M-1%"] > 0)]
elif flt == "Vol Spike >= 1.5x": df = df[df["Vol(x)"] >= 1.5]

def show_t(data, sc, cols, k):
    m = st.selectbox("Sort:", ["All", "🚀 Top Gainers", "🔻 Top Losers"], key=k)
    t = data.sort_values(sc, ascending=(m == "🔻 Top Losers"))
    if m != "All": t = t.head(30)
    pc = [c for c in cols if "%" in c and c != "52W High%"]
    st.dataframe(t[cols].style.background_gradient(subset=pc, cmap="RdYlGn", vmin=-8, vmax=8).format(precision=2), use_container_width=True, height=550, column_config={"Chart": st.column_config.LinkColumn("Chart", display_text="📈 Dext")})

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
    
