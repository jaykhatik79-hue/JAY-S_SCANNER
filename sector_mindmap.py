import streamlit as st, plotly.express as px
from sector_map import SEC_IDX

N50 = {"HDFCBANK","ICICIBANK","RELIANCE","INFY","BHARTIARTL","LT","ITC","TCS","AXISBANK","SBIN","KOTAKBANK","M&M","HINDUNILVR","BAJFINANCE","SUNPHARMA","NTPC","MARUTI","TITAN","HCLTECH","TATAMOTORS","ULTRACEMCO","POWERGRID","TRENT","ASIANPAINT","BEL","BAJAJFINSV","ONGC","ADANIPORTS","JSWSTEEL","COALINDIA","TATASTEEL","NESTLEIND","GRASIM","TECHM","WIPRO","HINDALCO","BAJAJ-AUTO","EICHERMOT","CIPLA","SBILIFE","DRREDDY","SHRIRAMFIN","HDFCLIFE","APOLLOHOSP","TATACONSUM","BPCL","BRITANNIA","HEROMOTOCO","INDUSINDBK","ADANIENT"}
BNK = {"HDFCBANK","ICICIBANK","SBIN","KOTAKBANK","AXISBANK","INDUSINDBK","BANKBARODA","PNB","FEDERALBNK","IDFCFIRSTB","AUBANK","CANBK"}

MCAP_SCORE = {
    "RELIANCE":175,"TCS":145,"HDFCBANK":135,"BHARTIARTL":98,"ICICIBANK":92,"INFY":78,"SBIN":72,"HINDUNILVR":58,"ITC":56,"LT":52,
    "HCLTECH":48,"BAJFINANCE":46,"SUNPHARMA":44,"MARUTI":41,"M&M":39,"KOTAKBANK":38,"AXISBANK":37,"ULTRACEMCO":34,"NTPC":34,"TITAN":32,
    "ONGC":31,"ADANIENT":29,"TATAMOTORS":28,"POWERGRID":28,"HAL":28,"BEL":24,"WIPRO":27,"COALINDIA":27,"JSWSTEEL":25,"ADANIPORTS":26,
    "BAJAJFINSV":26,"ASIANPAINT":24,"NESTLEIND":23,"TRENT":23,"TATASTEEL":21,"GRASIM":20,"TECHM":17,"HINDALCO":16,"BAJAJ-AUTO":24,
    "EICHERMOT":15,"CIPLA":14,"SBILIFE":15,"DRREDDY":12,"SHRIRAMFIN":12,"HDFCLIFE":15,"APOLLOHOSP":11,"TATACONSUM":11,"BPCL":14,
    "BRITANNIA":13,"HEROMOTOCO":10,"INDUSINDBK":9,"VEDL":18,"DLF":21,"ETERNAL":22,"JIOFIN":21,"DIVISLAB":16,"PIDILITIND":16,
    "SIEMENS":22,"IOC":20,"PFC":16,"RECLTD":15,"GAIL":13,"CHOLAFIN":12,"TVSMOTOR":12,"BANKBARODA":13,"VBL":19,"HAVELLS":11,
    "ABB":15,"DIXON":10,"LODHA":13,"GODREJCP":13,"CANBK":10,"AMBUJACEM":14,"CGPOWER":11,"INDIGO":18,"TORNTPHARM":11,"SHREECEM":10,
    "MOTHERSON":12,"LTIM":17,"PNB":12,"UNIONBANK":10,"ADANIPOWER":20,"ADANIGREEN":19,"ADANIENSOL":12,"JSWENERGY":11,"NHPC":9,
    "MAXHEALTH":10,"POLYCAB":10,"CUMMINSIND":10,"PERSISTENT":9,"COFORGE":7,"LUPIN":10,"ZYDUSLIFE":10,"AUROPHARMA":8,"DABUR":9,
    "MARICO":8,"COLPAL":8,"ICICIGI":9,"HDFCAMC":9,"MUTHOOTFIN":8,"NAUKRI":10,"BHEL":9,"IRCTC":7,"RVNL":9,"IRFC":18,"MAZDOCK":9,
    "BDL":5,"SOLARINDS":10,"SUZLON":8,"TATAPOWER":13,"TORNTPOWER":8,"SRF":8,"PIIND":6,"DMART":25,"HYUNDAI":15,"BSE":7,"MCX":4,
    "CDSL":4,"INDHOTEL":10,"OBEROIRLTY":8,"GODREJPROP":8,"PRESTIGE":7,"PHOENIXLTD":6,"BRIGADE":3,"SOBHA":2,"ANANTRAJ":2
}

def render_mindmap(df):
    dhan_tv = "".join(map(chr, [104,116,116,112,115,58,47,47,116,118,46,100,104,97,110,46,99,111,47,63,115,121,109,98,111,108,61,78,83,69,37,51,65]))
    all_secs = sorted(set(SEC_IDX.keys()) - {"NSE INDEX"})
    avail = [s for s in all_secs if s in df["Sector"].values]
    if not avail:
        st.info("Load Nifty 500 or Watchlist stocks to view Sector Mind-Map.")
        return
    sel_sec = st.selectbox("🏛️ Select Sector (All 25 NSE Sectors):", avail)
    df = df.copy()
    df["MCap"] = df["Stock"].map(MCAP_SCORE).fillna(2.0)
    sub = df[df["Sector"] == sel_sec].copy()
    tot_sec = sub["MCap"].sum() or 1.0
    sub["Wt %"] = (sub["MCap"] / tot_sec * 100).round(2)
    sub = sub.sort_values("Wt %", ascending=False)

    w_n50 = sub[sub["Stock"].isin(N50)]["MCap"].sum() / (df[df["Stock"].isin(N50)]["MCap"].sum() or 1.0) * 100
    w_bnk = sub[sub["Stock"].isin(BNK)]["MCap"].sum() / (df[df["Stock"].isin(BNK)]["MCap"].sum() or 1.0) * 100
    w_n500 = tot_sec / (df["MCap"].sum() or 1.0) * 100
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📊 Nifty 50 Wt%", f"{w_n50:.2f}%")
    c2.metric("🏦 Bank Nifty Wt%", f"{w_bnk:.2f}%")
    c3.metric("🏢 Nifty 500 Wt%", f"{w_n500:.2f}%")
    c4.link_button(f"📈 {sel_sec} Chart", f"{dhan_tv}{SEC_IDX.get(sel_sec, 'NIFTY')}", use_container_width=True)

    sub["Label"] = sub.apply(lambda r: f"<b>{r['Stock']} • {r['Wt %']:.1f}%</b><br>₹{r['Price']} ({r['D0%']:+.2f}%)", axis=1)
    fig = px.treemap(sub, path=[px.Constant(f"{sel_sec} ({len(sub)} Stocks)"), "Label"], values="Wt %", color="D0%", color_continuous_scale=["#b91c1c","#f8fafc","#15803d"], color_continuous_midpoint=0, hover_data={"Stock":True,"Wt %":True,"Price":True,"D0%":True,"D-1%":True,"D-2%":True,"D-3%":True,"W-1%":True,"M-1%":True})
    fig.update_traces(textinfo="label", textfont=dict(size=13))
    fig.update_layout(margin=dict(t=28,l=4,r=4,b=4), height=440, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

    pick = st.selectbox("👆 Tap / Select Stock for Previous 3D, Last Week & Last Month Moves:", sub["Stock"].tolist())
    r = sub[sub["Stock"] == pick].iloc[0]
    m1, m2, m3, m4, m5, m6, m7 = st.columns(7)
    m1.metric("Sector Wt%", f"{r['Wt %']:.2f}%")
    m2.metric("Today (D0)", f"{r['D0%']:+.2f}%")
    m3.metric("Prev 1D (D-1)", f"{r['D-1%']:+.2f}%")
    m4.metric("Prev 2D (D-2)", f"{r['D-2%']:+.2f}%")
    m5.metric("Prev 3D (D-3)", f"{r['D-3%']:+.2f}%")
    m6.metric("Last Week (W-1)", f"{r['W-1%']:+.2f}%")
    m7.metric("Last Month (M-1)", f"{r['M-1%']:+.2f}%")
    st.link_button(f"🚀 Open {pick} in Dhan Dext Engine", f"{dhan_tv}{pick}")
    
