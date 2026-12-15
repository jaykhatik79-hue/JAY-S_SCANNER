import streamlit as st, yfinance as yf, pandas as pd, plotly.express as px, requests, io
from sector_map import SEC_IDX, _GROUPS
import data_loader as dl

NSE_CSV = {
    "NIFTY BANK": "ind_niftybanklist.csv", "NIFTY PVT BANK": "ind_niftyprivatebanklist.csv",
    "NIFTY PSU BANK": "ind_niftypsubanklist.csv", "NIFTY FIN SERVICE": "ind_niftyfinancelist.csv",
    "NIFTY IT": "ind_niftyitlist.csv", "NIFTY AUTO": "ind_niftyautolist.csv",
    "NIFTY PHARMA": "ind_niftypharmalist.csv", "NIFTY HEALTHCARE": "ind_niftyhealthcarelist.csv",
    "NIFTY FMCG": "ind_niftyfmcglist.csv", "NIFTY METAL": "ind_niftymetallist.csv",
    "NIFTY ENERGY": "ind_niftyenergylist.csv", "NIFTY OIL & GAS": "ind_niftyoilgaslist.csv",
    "NIFTY REALTY": "ind_niftyrealtylist.csv", "NIFTY INFRA": "ind_niftyinfralist.csv",
    "NIFTY MEDIA": "ind_niftymedialist.csv", "NIFTY CONSR DURBL": "ind_niftyconsumerdurableslist.csv",
    "NIFTY COMMODITIES": "ind_niftycommoditieslist.csv", "NIFTY PSE": "ind_niftypselist.csv"
}

N50_FF = {"HDFCBANK":11.8,"ICICIBANK":8.2,"RELIANCE":8.5,"INFY":5.8,"BHARTIARTL":4.1,"LT":3.9,"ITC":4.1,"TCS":3.8,"AXISBANK":3.1,"SBIN":3.1,"KOTAKBANK":2.5,"M&M":2.4,"HINDUNILVR":2.1,"BAJFINANCE":1.9,"SUNPHARMA":1.8,"NTPC":1.6,"MARUTI":1.5,"TITAN":1.4,"HCLTECH":1.6,"TATAMOTORS":1.5,"ULTRACEMCO":1.2,"POWERGRID":1.3,"TRENT":1.3,"ASIANPAINT":1.1,"BEL":1.0,"BAJAJFINSV":0.9,"ONGC":1.0,"ADANIPORTS":0.9,"JSWSTEEL":0.8,"COALINDIA":0.9,"TATASTEEL":1.1,"NESTLEIND":0.8,"GRASIM":0.8,"TECHM":0.9,"WIPRO":0.7,"HINDALCO":0.9,"BAJAJ-AUTO":0.9,"EICHERMOT":0.7,"CIPLA":0.8,"SBILIFE":0.7,"DRREDDY":0.7,"SHRIRAMFIN":0.8,"HDFCLIFE":0.7,"APOLLOHOSP":0.6,"TATACONSUM":0.6,"BPCL":0.6,"BRITANNIA":0.6,"HEROMOTOCO":0.6,"INDUSINDBK":0.7,"ADANIENT":0.7}
BNK_FF = {"HDFCBANK":28.5,"ICICIBANK":24.2,"SBIN":10.2,"KOTAKBANK":9.8,"AXISBANK":9.5,"INDUSINDBK":5.4,"BANKBARODA":2.9,"PNB":2.3,"FEDERALBNK":2.4,"IDFCFIRSTB":1.8,"AUBANK":1.7,"CANBK":1.3}

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_nse_constituents(csv_name):
    if not csv_name: return []
    b1 = "".join(map(chr, [104,116,116,112,115,58,47,47,119,119,119,46,110,105,102,116,121,105,110,100,105,99,101,115,46,99,111,109,47,73,110,100,101,120,67,111,110,115,116,105,116,117,101,110,116,47]))
    b2 = "".join(map(chr, [104,116,116,112,115,58,47,47,110,115,101,97,114,99,104,105,118,101,115,46,110,115,101,105,110,100,105,97,46,99,111,109,47,99,111,110,116,101,110,116,47,105,110,100,105,99,101,115,47]))
    hdr = {"User-Agent": "Mozilla/5.0"}
    for base in [b1, b2]:
        try:
            r = requests.get(f"{base}{csv_name}", headers=hdr, timeout=8)
            if r.status_code == 200 and "Symbol" in r.text:
                df_w = pd.read_csv(io.StringIO(r.text))
                return [str(s).strip().upper() for s in df_w["Symbol"].dropna()]
        except Exception: continue
    return []

@st.cache_data(ttl=86400, show_spinner=False)
def get_ff_mcaps(syms):
    out = {}
    for s in syms:
        try:
            tk = yf.Ticker(f"{s}.NS")
            fi, info = tk.fast_info, tk.info or {}
            lp = float(getattr(fi, "last_price", 0) or 0)
            ff = float(info.get("floatShares") or getattr(fi, "shares", 0) or 0)
            out[s] = (ff * lp) if (ff > 0 and lp > 0) else float(getattr(fi, "market_cap", 1e10) or 1e10)
        except Exception: out[s] = 1e10
    return out

def _pill(label, val, is_pct=True):
    clr = "#22c55e" if val > 0 else ("#ef4444" if val < 0 else "#94a3b8")
    bg = "rgba(34,197,94,0.12)" if val > 0 else ("rgba(239,68,68,0.12)" if val < 0 else "rgba(148,163,184,0.1)")
    txt = f"{val:+.2f}%" if is_pct else f"{val:.2f}%"
    return f"<div style='background:{bg};border:1px solid {clr}44;border-radius:10px;padding:8px 6px;text-align:center;'><div style='font-size:11px;color:#94a3b8;'>{label}</div><div style='font-size:16px;font-weight:700;color:{clr};'>{txt}</div></div>"

def render_mindmap():
    all_secs = sorted(set(SEC_IDX.keys()) - {"NSE INDEX"})
    sel_sec = st.selectbox("🔍 Search & Select Sector (All 25 NSE Sectors):", all_secs, key="mm_sec_search")

    nse_list = fetch_nse_constituents(NSE_CSV.get(sel_sec, ""))
    target_syms = nse_list if nse_list else _GROUPS.get(sel_sec, "").split()
    if not target_syms:
        st.warning(f"No stocks configured for {sel_sec}.")
        return

    with st.spinner(f"Loading {sel_sec} ({len(target_syms)} stocks)..."):
        dmap = dl.get_hist(tuple(f"{s}.NS" for s in target_syms[:50]))
        sub = dl.candle_df(dmap, 3, 2, 3)

    if sub is None or sub.empty:
        st.warning(f"No live data available for {sel_sec}.")
        return

    ff_map = get_ff_mcaps(tuple(sub["Stock"].tolist()))
    sub["FF"] = sub["Stock"].map(ff_map).fillna(1e10)
    sub["Wt %"] = (sub["FF"] / (sub["FF"].sum() or 1.0) * 100).round(2)
    sub = sub.sort_values("Wt %", ascending=False)

    sec_syms = set(sub["Stock"].tolist())
    w_n50 = sum(v for k, v in N50_FF.items() if k in sec_syms)
    w_bnk = sum(v for k, v in BNK_FF.items() if k in sec_syms)
    w_n500 = w_n50 * 0.72 + (len(sec_syms) * 0.12)
    top_g = sub.sort_values("D0%", ascending=False).iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📊 Nifty 50 Wt%", f"{w_n50:.2f}%")
    c2.metric("🏦 Bank Nifty Wt%", f"{w_bnk:.2f}%")
    c3.metric("🏢 Nifty 500 Wt%", f"{w_n500:.2f}%")
    c4.metric("🚀 Sector Leader", f"{top_g['Stock']}", f"{top_g['D0%']:+.2f}%")

    sub["Label"] = sub.apply(lambda r: f"<b>{r['Stock']} • {r['Wt %']:.2f}%</b><br>₹{r['Price']} ({r['D0%']:+.2f}%)", axis=1)
    fig = px.treemap(sub, path=[px.Constant(f"🗺️ {sel_sec} ({len(sub)} Stocks)"), "Label"], values="Wt %", color="D0%", color_continuous_scale=["#991b1b","#1e293b","#166534"], color_continuous_midpoint=0, hover_data={"Stock":True,"Wt %":True,"Price":True,"D0%":True,"D-1%":True,"D-2%":True,"D-3%":True,"W-1%":True,"M-1%":True})
    fig.update_traces(textinfo="label", textfont=dict(size=13, color="#f8fafc"), marker=dict(line=dict(width=1.5, color="#0f172a")))
    fig.update_layout(margin=dict(t=32,l=4,r=4,b=4), height=440, coloraxis_showscale=False, paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("#### 🔎 Stock Deep-Dive (Previous 3 Days, Last Week & Last Month)")
    pick = st.selectbox("🔍 Search & Select Stock in this Sector:", sub["Stock"].tolist(), key="mm_stk_search")
    r = sub[sub["Stock"] == pick].iloc[0]
    cols = st.columns(7)
    cards = [
        ("Sector Wt%", r["Wt %"], False), ("Today (D0)", r["D0%"], True),
        ("Prev 1D (D-1)", r["D-1%"], True), ("Prev 2D (D-2)", r["D-2%"], True),
        ("Prev 3D (D-3)", r["D-3%"], True), ("Last Week (W-1)", r["W-1%"], True),
        ("Last Month (M-1)", r["M-1%"], True)
    ]
    for col, (lbl, val, pct) in zip(cols, cards):
        col.markdown(_pill(lbl, val, pct), unsafe_allow_html=True)
        
