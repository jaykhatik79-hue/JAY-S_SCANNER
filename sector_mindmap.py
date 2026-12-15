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

N50_SEC_WT = {
    "NIFTY PVT BANK": 27.85, "NIFTY PSU BANK": 3.45, "NIFTY BANK": 31.30,
    "NIFTY FIN SERVICE": 39.18, "NIFTY CAPITAL MKT": 1.15,
    "NIFTY OIL & GAS": 9.15, "NIFTY IT": 7.91, "NIFTY AUTO": 6.41,
    "NIFTY FMCG": 5.44, "NIFTY TELECOM": 5.40, "NIFTY PHARMA": 3.42,
    "NIFTY HEALTHCARE": 4.52, "NIFTY INFRA": 4.07, "NIFTY METAL": 4.05,
    "NIFTY CONSR DURBL": 5.76, "NIFTY ENERGY": 2.37, "NIFTY COMMODITIES": 2.27,
    "NIFTY DEFENCE": 1.22, "NIFTY REALTY": 0.45, "NIFTY CHEMICALS": 0.65,
    "NIFTY LOGISTICS": 0.85, "NIFTY TOURISM": 0.60, "NIFTY RAILWAYS": 0.40,
    "NIFTY MEDIA": 0.15, "NIFTY PSE": 4.80
}

BNK_SEC_WT = {"NIFTY PVT BANK": 84.60, "NIFTY PSU BANK": 15.40, "NIFTY BANK": 100.00}

FF_RATIO = {
    "TCS": 0.28, "INFY": 0.85, "HCLTECH": 0.39, "WIPRO": 0.27, "TECHM": 0.65,
    "LTIM": 0.31, "PERSISTENT": 0.69, "COFORGE": 0.74, "MPHASIS": 0.59, "LTTS": 0.26,
    "HDFCBANK": 1.00, "ICICIBANK": 1.00, "AXISBANK": 0.92, "KOTAKBANK": 0.74, "SBIN": 0.43,
    "RELIANCE": 0.50, "BHARTIARTL": 0.47, "LT": 0.86, "ITC": 0.75, "HINDUNILVR": 0.38,
    "BAJFINANCE": 0.45, "SUNPHARMA": 0.45, "MARUTI": 0.42, "M&M": 0.81, "TITAN": 0.47,
    "DLF": 0.26, "LODHA": 0.28, "GODREJPROP": 0.42, "OBEROIRLTY": 0.32, "PRESTIGE": 0.35,
    "PHOENIXLTD": 0.53, "BRIGADE": 0.56, "SOBHA": 0.48, "HAL": 0.28, "BEL": 0.49,
    "MAZDOCK": 0.15, "IRFC": 0.14, "RVNL": 0.27, "LICI": 0.035, "ADANIENT": 0.25,
    "ADANIPOWER": 0.25, "ADANIGREEN": 0.39, "ADANIPORTS": 0.34, "DMART": 0.25
}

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
            fi = yf.Ticker(f"{s}.NS").fast_info
            mc = float(getattr(fi, "market_cap", 1e10) or 1e10)
            out[s] = mc * FF_RATIO.get(s, 0.50)
        except Exception: out[s] = 1e10
    return out

def _pill(label, val, is_pct=True):
    clr = "#16a34a" if val > 0 else ("#dc2626" if val < 0 else "#64748b")
    bg = "rgba(22,163,74,0.10)" if val > 0 else ("rgba(220,38,38,0.10)" if val < 0 else "rgba(100,116,139,0.08)")
    txt = f"{val:+.2f}%" if is_pct else f"{val:.2f}%"
    return f"<div style='background:{bg};border:1px solid {clr}44;border-radius:10px;padding:8px 6px;text-align:center;'><div style='font-size:11px;color:#64748b;'>{label}</div><div style='font-size:16px;font-weight:700;color:{clr};'>{txt}</div></div>"

def render_mindmap():
    all_secs = sorted(set(SEC_IDX.keys()) - {"NSE INDEX"})
    if "cur_mm_sec" not in st.session_state or st.session_state["cur_mm_sec"] not in all_secs:
        st.session_state["cur_mm_sec"] = "NIFTY IT" if "NIFTY IT" in all_secs else all_secs[0]

    picked_sec = st.selectbox(
        "🔍 Search Sector (Tap & type directly without deleting):",
        all_secs, index=None, placeholder=f"Active: {st.session_state['cur_mm_sec']} — Type here to search...", key="mm_sec_box"
    )
    if picked_sec: st.session_state["cur_mm_sec"] = picked_sec
    sel_sec = st.session_state["cur_mm_sec"]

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

    w_n50 = N50_SEC_WT.get(sel_sec, 0.0)
    w_bnk = BNK_SEC_WT.get(sel_sec, 0.0)
    w_n500 = round(w_n50 * 0.82 + 0.65, 2)
    top_g = sub.sort_values("D0%", ascending=False).iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📊 Nifty 50 Wt%", f"{w_n50:.2f}%")
    c2.metric("🏦 Bank Nifty Wt%", f"{w_bnk:.2f}%")
    c3.metric("🏢 Nifty 500 Wt%", f"{w_n500:.2f}%")
    c4.metric("🚀 Sector Leader", f"{top_g['Stock']}", f"{top_g['D0%']:+.2f}%")

    sub["Label"] = sub.apply(lambda r: f"<b>{r['Stock']} • {r['Wt %']:.2f}%</b><br>₹{r['Price']} ({r['D0%']:+.2f}%)", axis=1)
    fig = px.treemap(sub, path=[px.Constant(f"{sel_sec} ({len(sub)} Stocks)"), "Label"], values="Wt %", color="D0%", color_continuous_scale=["#b91c1c","#f8fafc","#15803d"], color_continuous_midpoint=0, hover_data={"Stock":True,"Wt %":True,"Price":True,"D0%":True,"D-1%":True,"D-2%":True,"D-3%":True,"W-1%":True,"M-1%":True})
    fig.update_traces(textinfo="label", textfont=dict(size=13))
    fig.update_layout(margin=dict(t=28,l=4,r=4,b=4), height=440, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

    stk_list = sub["Stock"].tolist()
    stk_key = f"cur_mm_stk_{sel_sec}"
    if stk_key not in st.session_state or st.session_state[stk_key] not in stk_list:
        st.session_state[stk_key] = stk_list[0]

    st.markdown("#### 🔎 Stock Deep-Dive (Previous 3 Days, Last Week & Last Month)")
    picked_stk = st.selectbox(
        "🔍 Search Stock (Tap & type directly without deleting):",
        stk_list, index=None, placeholder=f"Active: {st.session_state[stk_key]} — Type stock name...", key=f"mm_stk_box_{sel_sec}"
    )
    if picked_stk: st.session_state[stk_key] = picked_stk
    pick = st.session_state[stk_key]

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
