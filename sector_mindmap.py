import streamlit as st, yfinance as yf, pandas as pd, plotly.express as px, json, os
from sector_map import SEC_IDX, _GROUPS
import data_loader as dl

KWS = {"NIFTY FIN SERVICE":["financial services"],"NIFTY OIL & GAS":["oil, gas","oil gas"],"NIFTY IT":["information technology"],"NIFTY AUTO":["automobile"],"NIFTY FMCG":["fast moving consumer"],"NIFTY TELECOM":["telecommunication"],"NIFTY HEALTHCARE":["healthcare"],"NIFTY PHARMA":["healthcare"],"NIFTY INFRA":["construction","capital goods"],"NIFTY METAL":["metals"],"NIFTY CONSR DURBL":["consumer durables","consumer services"],"NIFTY ENERGY":["power"],"NIFTY COMMODITIES":["construction materials","chemicals"],"NIFTY CHEMICALS":["chemicals"],"NIFTY REALTY":["realty"],"NIFTY MEDIA":["media"],"NIFTY LOGISTICS":["services"]}

def _load_nse_json():
    if os.path.exists("nse_weights.json"):
        try:
            with open("nse_weights.json", "r", encoding="utf-8") as f: return json.load(f)
        except Exception: pass
    return {}

@st.cache_data(ttl=86400, show_spinner=False)
def get_ff_w(syms):
    out = {s: float(getattr(yf.Ticker(f"{s}.NS").fast_info,"market_cap",1e10) or 1e10) for s in syms}
    tot = sum(out.values()) or 1.0
    return {k: round(v / tot * 100, 2) for k, v in out.items()}

def _pill(l, v, p=True):
    c = "#16a34a" if v > 0 else ("#dc2626" if v < 0 else "#64748b")
    bg = "rgba(22,163,74,0.1)" if v > 0 else ("rgba(220,38,38,0.1)" if v < 0 else "rgba(100,116,139,0.08)")
    return f"<div style='background:{bg};border:1px solid {c}44;border-radius:10px;padding:8px 6px;text-align:center;'><div style='font-size:11px;color:#64748b;'>{l}</div><div style='font-size:16px;font-weight:700;color:{c};'>{f'{v:+.2f}%' if p else f'{v:.2f}%'}</div></div>"

def render_mindmap():
    secs = sorted(set(SEC_IDX.keys()) - {"NSE INDEX"})
    st.session_state.setdefault("cur_mm_sec", "NIFTY OIL & GAS")
    pk = st.selectbox("🔍 Search Sector (Tap & type directly):", secs, index=None, placeholder=f"Active: {st.session_state['cur_mm_sec']} — Type here...", key="mm_sec_box")
    if pk: st.session_state["cur_mm_sec"] = pk
    sec = st.session_state["cur_mm_sec"]

    all_w = _load_nse_json()
    sec_w = all_w.get(sec, {})
    tsyms = list(sec_w.keys()) if sec_w else _GROUPS.get(sec, "").split()
    if not tsyms: st.warning(f"No stocks for {sec}."); return

    with st.spinner(f"Loading {sec}..."): sub = dl.candle_df(dl.get_hist(tuple(f"{s}.NS" for s in tsyms[:50])), 3, 2, 3)
    if sub is None or sub.empty: st.warning("No live data."); return

    if sec_w:
        sub["Wt %"] = sub["Stock"].map(sec_w).fillna(0.0).round(2)
        tag = "✅ Exact NSE Official Factsheet Weightage (Auto-Synced)"
    else:
        sub["Wt %"] = sub["Stock"].map(get_ff_w(tuple(sub["Stock"].tolist()))).fillna(1.0).round(2)
        tag = "⚠️ Run GitHub Action once to sync exact NSE weights"

    sub = sub[sub["Wt %"] > 0].sort_values("Wt %", ascending=False)
    kws = KWS.get(sec, [])
    w50 = sum(v for k, v in all_w.get("NIFTY 50", {}).items() if any(w in k for w in kws))
    w500 = sum(v for k, v in all_w.get("NIFTY 500", {}).items() if any(w in k for w in kws))
    wbnk = 84.60 if sec == "NIFTY PVT BANK" else (15.40 if sec == "NIFTY PSU BANK" else (100.0 if sec == "NIFTY BANK" else 0.0))
    top = sub.sort_values("D0%", ascending=False).iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📊 Nifty 50 Wt%", f"{w50:.2f}%"); c2.metric("🏦 Bank Nifty Wt%", f"{wbnk:.2f}%")
    c3.metric("🏢 Nifty 500 Wt%", f"{w500:.2f}%"); c4.metric("🚀 Sector Leader", f"{top['Stock']}", f"{top['D0%']:+.2f}%")
    st.caption(tag)

    sub["Label"] = sub.apply(lambda r: f"<b>{r['Stock']} • {r['Wt %']:.2f}%</b><br>₹{r['Price']} ({r['D0%']:+.2f}%)", axis=1)
    fig = px.treemap(sub, path=[px.Constant(f"{sec} ({len(sub)} Stocks)"), "Label"], values="Wt %", color="D0%", color_continuous_scale=["#b91c1c","#f8fafc","#15803d"], color_continuous_midpoint=0, hover_data={"Stock":True,"Wt %":True,"Price":True,"D0%":True,"D-1%":True,"D-2%":True,"D-3%":True,"W-1%":True,"M-1%":True})
    fig.update_traces(textinfo="label", textfont=dict(size=13)); fig.update_layout(margin=dict(t=28,l=4,r=4,b=4), height=440, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True, key=f"treemap_{sec}")

    slist, skey = sub["Stock"].tolist(), f"cur_mm_stk_{sec}"
    if skey not in st.session_state or st.session_state[skey] not in slist: st.session_state[skey] = slist[0]
    st.markdown("#### 🔎 Stock Deep-Dive (Previous 3 Days, Last Week & Last Month)")
    ps = st.selectbox("🔍 Search Stock (Tap & type directly):", slist, index=None, placeholder=f"Active: {st.session_state[skey]} — Type stock...", key=f"mm_stk_box_{sec}")
    if ps: st.session_state[skey] = ps
    r = sub[sub["Stock"] == st.session_state[skey]].iloc[0]
    for col, (lbl, val, pct) in zip(st.columns(7), [("Sector Wt%",r["Wt %"],False),("Today (D0)",r["D0%"],True),("Prev 1D (D-1)",r["D-1%"],True),("Prev 2D (D-2)",r["D-2%"],True),("Prev 3D (D-3)",r["D-3%"],True),("Last Week (W-1)",r["W-1%"],True),("Last Month (M-1)",r["M-1%"],True)]):
        col.markdown(_pill(lbl, val, pct), unsafe_allow_html=True)
        
