import streamlit as st
from ds_engine import scan_all_tf
from data_loader import clean_syms, get_n500, load_wl, get_hist, candle_df

st.set_page_config(page_title="JAY'S SCANNER", page_icon="📈", layout="wide")
st.title("📈 JAY'S STOCK RESEARCH SCANNER")
st.caption("300+ Multi-User EOD Scanner | Multi-TF Candles + Institutional Demand & Supply Confluence Engine")

n500, profs = get_n500(), load_wl()
with st.sidebar:
    if st.button("🔄 Refresh EOD Data", use_container_width=True): st.cache_data.clear(); st.rerun()
    uch = st.selectbox("👤 User Watchlist:", list(profs.keys()) + ["Custom Paste"])
    wlt = st.text_area("Watchlist (300+):", "" if uch=="Custom Paste" else profs[uch], height=100)
    cwl = clean_syms(wlt)
    st.caption(f"Unique stocks: **{len(cwl)}**")
    wl = [f"{s}.NS" for s in cwl]
    cd, cw, cm = st.slider("Compare Days",2,15,3), st.slider("Compare Weeks",1,12,2), st.slider("Compare Months",1,12,3)
    flt = st.selectbox("Streak Filter:", ["All","3W Green (W0,W-1,W-2 > 0)","2M Green (M0,M-1 > 0)","Vol Spike >= 1.5x"])

sec = st.radio("📂 Section:", [f"⭐ {uch} ({len(wl)})","🏢 Nifty 500","🎯 Demand & Supply Scanner"], horizontal=True)
if sec == "🎯 Demand & Supply Scanner":
    src = st.radio("Scan On:", [f"My Watchlist ({len(wl)})","Nifty 500"], horizontal=True)
    tks = wl if src.startswith("My Watchlist") else n500["Ticker"].tolist()
elif sec.startswith("⭐"): tks = wl
else:
    sch = st.selectbox("Sector:", ["All"] + sorted(n500["Industry"].dropna().unique().tolist()))
    tks = n500["Ticker"].tolist() if sch=="All" else n500[n500["Industry"]==sch]["Ticker"].tolist()

with st.spinner(f"Loading 5Y EOD data for {len(tks)} stocks..."): dmap = get_hist(tuple(tks))
if not dmap: st.warning("No data loaded."); st.stop()

def style_ds_cells(row):
    styles = []
    for col in row.index:
        val = row[col]
        bg = ""
        if col == "Zone":
            bg = "background-color: rgba(0, 200, 83, 0.24);" if "DEMAND" in str(val) else "background-color: rgba(255, 82, 82, 0.24);"
        elif col == "Status":
            if "IN ZONE" in str(val): bg = "background-color: rgba(255, 179, 0, 0.30);"
            elif "NEAR ZONE" in str(val): bg = "background-color: rgba(255, 213, 79, 0.18);"
            elif "FRESH" in str(val): bg = "background-color: rgba(38, 166, 154, 0.22);"
        elif col == "Aligned TFs":
            if "(3 TF)" in str(val) or "(4 TF)" in str(val) or "(5 TF)" in str(val) or "(6 TF)" in str(val):
                bg = "background-color: rgba(156, 39, 176, 0.28);"
            elif "(2 TF)" in str(val):
                bg = "background-color: rgba(171, 71, 188, 0.16);"
        elif col == "Score":
            if "A+" in str(val): bg = "background-color: rgba(46, 125, 50, 0.28);"
            elif "(A)" in str(val): bg = "background-color: rgba(102, 187, 106, 0.16);"
        elif col == "Dist %":
            if abs(float(val)) <= 1.5: bg = "background-color: rgba(255, 193, 7, 0.24);"
            elif abs(float(val)) <= 3.0: bg = "background-color: rgba(255, 224, 130, 0.12);"
        elif col == "Risk %":
            if float(val) <= 3.0: bg = "background-color: rgba(76, 175, 80, 0.18);"
            elif float(val) > 6.0: bg = "background-color: rgba(239, 83, 80, 0.18);"
        elif col == "Leg Move %":
            v_num = float(val)
            if v_num > 15.0: bg = "background-color: rgba(21, 101, 192, 0.45);"
            elif v_num > 10.0: bg = "background-color: rgba(41, 182, 246, 0.30);"
            else: bg = "background-color: rgba(179, 229, 252, 0.14);"
        elif col in ["Origin", "Leg-Out"] and ("Break" in str(val) or "GAP" in str(val)):
            bg = "background-color: rgba(0, 188, 212, 0.20);"
        styles.append(bg)
    return styles

if sec == "🎯 Demand & Supply Scanner":
    st.subheader("🎯 Institutional Demand & Supply Engine (1Y + 6M + 3M + 1M + 1W + 1D)")
    with st.expander("🎛️ Zone Quality Controls", expanded=True):
        c1,c2,c3,c4 = st.columns(4)
        tfv = c1.selectbox("1. Timeframe:", ["All Timeframes (Confluence)","Daily (1D)","Weekly (1W)","Monthly (1M)","Quarterly (3M)","Half-Yearly (6M)","Yearly (1Y)"])
        cfg = {"legin":c2.selectbox("2. Leg-In:",["Any Leg-In","Exciting (Body>=55%)"]),"max_b":c3.slider("3. Max Base:",1,4,2),"b_body":c4.slider("4. Base Body%:",25,50,40)}
        c5,c6,c7,c8 = st.columns(4)
        cfg.update({"lo_cnt":c5.slider("5. Min Leg-Out Candles:",1,3,1),"lo_mult":c6.slider("6. Leg-Out Mult:",1.5,4.0,2.0,0.25),"lo_body":c7.slider("7. Leg-Out Body%:",50,85,65),"min_vol":c8.slider("8. Min Vol(x):",1.0,3.0,1.5,0.1)})
        c9,c10,c11,c12 = st.columns(4)
        cfg.update({"fresh":c9.selectbox("9. Freshness:",["100% Untested","Allow Tested"]),"ema":c10.selectbox("10. EMA Filter:",["Off","Above 20 EMA","Above 50 EMA"]),"near":c11.slider("11. Near Zone%:",1.0,8.0,3.0,0.5),"gap":c12.checkbox("12. ⚡ Gap Only",False)})
    df_ds = scan_all_tf(dmap, cfg)
    if df_ds.empty: st.info("No zones matched. Adjust sliders."); st.stop()
    tfm = {"Daily (1D)":"1D","Weekly (1W)":"1W","Monthly (1M)":"1M","Quarterly (3M)":"3M","Half-Yearly (6M)":"6M","Yearly (1Y)":"1Y"}
    if tfv != "All Timeframes (Confluence)": df_ds = df_ds[df_ds["TF"]==tfm[tfv]]
    f1,f2,f3,f4 = st.columns(4)
    zf, cf, sf = f1.selectbox("Zone:",["All","🟢 DEMAND","🔴 SUPPLY"]), f2.selectbox("Alignment:",["All","🌟 2+ TFs Aligned","🔥 3+ TFs Aligned"]), f3.selectbox("Score:",["All","A+ (9-10/10)","A & A+ (7-10/10)"])
    f4.metric("Zones Found", len(df_ds))
    if zf!="All": df_ds = df_ds[df_ds["Zone"]==zf]
    if cf=="🌟 2+ TFs Aligned": df_ds = df_ds[df_ds["_tfc"]>=2]
    elif cf=="🔥 3+ TFs Aligned": df_ds = df_ds[df_ds["_tfc"]>=3]
    if sf=="A+ (9-10/10)": df_ds = df_ds[df_ds["_sc"]>=9]
    elif sf=="A & A+ (7-10/10)": df_ds = df_ds[df_ds["_sc"]>=7]
    df_ds = df_ds.sort_values(["_p","_ad","_tfc","_sc"], ascending=[True,True,False,False])
    dcols = ["Stock","Chart","Zone","TF","Aligned TFs","Status","Score","CMP","Proximal","Distal","Dist %","Risk %","Leg Move %","Leg Pts","Pattern","Origin","Leg-Out","Vol(x)"]
    sty = df_ds[dcols].style.apply(style_ds_cells, axis=1).format({"CMP":"{:.2f}","Proximal":"{:.2f}","Distal":"{:.2f}","Dist %":"{:.2f}","Risk %":"{:.2f}","Leg Move %":"{:.2f}","Leg Pts":"{:.2f}","Vol(x)":"{:.2f}"})
    st.dataframe(sty, use_container_width=True, height=580, column_config={"Chart":st.column_config.LinkColumn("Chart",display_text="📈 Dext")})
    st.stop()

df = candle_df(dmap, cd, cw, cm)
if sec=="🏢 Nifty 500": df = df.merge(n500[["Symbol","Industry"]], left_on="Stock", right_on="Symbol", how="left").drop(columns=["Symbol"])
if flt=="3W Green (W0,W-1,W-2 > 0)": df = df[(df["W0%"]>0)&(df["W-1%"]>0)&(df["W-2%"]>0)]
elif flt=="2M Green (M0,M-1 > 0)": df = df[(df["M0%"]>0)&(df["M-1%"]>0)]
elif flt=="Vol Spike >= 1.5x": df = df[df["Vol(x)"]>=1.5]

def show_t(data, sc, cols, k):
    m = st.selectbox("Sort:", ["All","🚀 Top Gainers","🔻 Top Losers"], key=k)
    t = data.sort_values(sc, ascending=(m=="🔻 Top Losers"))
    if m!="All": t = t.head(30)
    pc = [c for c in cols if "%" in c and c!="52W High%"]
    st.dataframe(t[cols].style.background_gradient(subset=pc, cmap="RdYlGn", vmin=-8, vmax=8).format(precision=2), use_container_width=True, height=550, column_config={"Chart":st.column_config.LinkColumn("Chart",display_text="📈 Dext")})

t1,t2,t3,t4,t5,t6,t7,t8 = st.tabs(["1️⃣ Daily","2️⃣ Weekly(W0..W-6)","3️⃣ Monthly(M0..M-6)","4️⃣ W0 Focus","5️⃣ W-1 Focus","6️⃣ M0 Focus","7️⃣ M-1 Focus","8️⃣ 6M & Yearly"])
b = ["Stock","Chart","Price"] + (["Industry"] if "Industry" in df.columns else [])
with t1: show_t(df,"Today %",b+["Today %","Vol(x)","52W High%",f"Last {cd}D%",f"Last {cw}W%",f"Last {cm}M%"],"k1")
with t2: show_t(df,"W0%",b+["W0%","W-1%","W-2%","W-3%","W-4%","W-5%","W-6%"],"k2")
with t3: show_t(df,"M0%",b+["M0%","M-1%","M-2%","M-3%","M-4%","M-5%","M-6%"],"k3")
with t4: show_t(df,"W0%",b+["W0%","W-1%","Today %","Vol(x)","52W High%"],"k4")
with t5: show_t(df,"W-1%",b+["W-1%","W0%","W-2%","Vol(x)"],"k5")
with t6: show_t(df,"M0%",b+["M0%","M-1%","W0%","Vol(x)","52W High%"],"k6")
with t7: show_t(df,"M-1%",b+["M-1%","M0%","M-2%","Vol(x)"],"k7")
with t8: show_t(df,"Y0 (1Y)%",b+["HY0 (6M)%","HY-1%","HY-2%","Y0 (1Y)%","Y-1%","Y-2%","Y-3%"],"k8")
    
