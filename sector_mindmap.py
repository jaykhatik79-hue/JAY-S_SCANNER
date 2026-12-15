import streamlit as st, yfinance as yf, pandas as pd, plotly.express as px, requests, io, re
from pypdf import PdfReader
from sector_map import SEC_IDX, _GROUPS
import data_loader as dl

PDFS = {"NIFTY BANK":"ind_nifty_bank.pdf","NIFTY PVT BANK":"ind_nifty_private_bank.pdf","NIFTY PSU BANK":"ind_nifty_psu_bank.pdf","NIFTY FIN SERVICE":"ind_nifty_finance.pdf","NIFTY IT":"ind_nifty_it.pdf","NIFTY AUTO":"ind_nifty_auto.pdf","NIFTY PHARMA":"ind_nifty_pharma.pdf","NIFTY HEALTHCARE":"ind_nifty_healthcare.pdf","NIFTY FMCG":"ind_nifty_fmcg.pdf","NIFTY METAL":"ind_nifty_metal.pdf","NIFTY ENERGY":"ind_nifty_energy.pdf","NIFTY OIL & GAS":"ind_nifty_oil_gas.pdf","NIFTY REALTY":"ind_nifty_realty.pdf","NIFTY INFRA":"ind_nifty_infra.pdf","NIFTY MEDIA":"ind_nifty_media.pdf","NIFTY CONSR DURBL":"ind_nifty_consumer_durables.pdf","NIFTY COMMODITIES":"ind_nifty_commodities.pdf","NIFTY PSE":"ind_nifty_pse.pdf"}
CSVS = {"NIFTY BANK":"ind_niftybanklist.csv","NIFTY PVT BANK":"ind_niftyprivatebanklist.csv","NIFTY PSU BANK":"ind_niftypsubanklist.csv","NIFTY FIN SERVICE":"ind_niftyfinancelist.csv","NIFTY IT":"ind_niftyitlist.csv","NIFTY AUTO":"ind_niftyautolist.csv","NIFTY PHARMA":"ind_niftypharmalist.csv","NIFTY HEALTHCARE":"ind_niftyhealthcarelist.csv","NIFTY FMCG":"ind_niftyfmcglist.csv","NIFTY METAL":"ind_niftymetallist.csv","NIFTY ENERGY":"ind_niftyenergylist.csv","NIFTY OIL & GAS":"ind_niftyoilgaslist.csv","NIFTY REALTY":"ind_niftyrealtylist.csv","NIFTY INFRA":"ind_niftyinfralist.csv","NIFTY MEDIA":"ind_niftymedialist.csv","NIFTY CONSR DURBL":"ind_niftyconsumerdurableslist.csv","NIFTY COMMODITIES":"ind_niftycommoditieslist.csv","NIFTY PSE":"ind_niftypselist.csv"}
KWS = {"NIFTY FIN SERVICE":["financial services"],"NIFTY OIL & GAS":["oil, gas","oil gas"],"NIFTY IT":["information technology"],"NIFTY AUTO":["automobile"],"NIFTY FMCG":["fast moving consumer"],"NIFTY TELECOM":["telecommunication"],"NIFTY HEALTHCARE":["healthcare"],"NIFTY PHARMA":["healthcare"],"NIFTY INFRA":["construction","capital goods"],"NIFTY METAL":["metals"],"NIFTY CONSR DURBL":["consumer durables","consumer services"],"NIFTY ENERGY":["power"],"NIFTY COMMODITIES":["construction materials","chemicals"],"NIFTY CHEMICALS":["chemicals"],"NIFTY REALTY":["realty"],"NIFTY MEDIA":["media"],"NIFTY LOGISTICS":["services"]}
ALIAS = {"relianceindustries":"RELIANCE","oilnaturalgas":"ONGC","bharatpetroleum":"BPCL","indianoil":"IOC","gail":"GAIL","hindustanpetroleum":"HINDPETRO","petronetlng":"PETRONET","oil":"OIL","aegislogistics":"AEGISLOG","adanitotalgas":"ATGL"}

def _nm(t): return re.sub(r"[^a-z0-9]", "", re.sub(r"\b(limited|ltd|india|industries|corporation|corp|company|co|the|of|and)\b", "", str(t).lower()))

@st.cache_data(ttl=86400, show_spinner=False)
def get_pdf(fn):
    u = "".join(map(chr,[104,116,116,112,115,58,47,47,119,119,119,46,110,105,102,116,121,105,110,100,105,99,101,115,46,99,111,109,47,70,97,99,116,115,104,101,101,116,47]))
    try:
        r = requests.get(f"{u}{fn}", headers={"User-Agent":"Mozilla/5.0","Referer":u}, timeout=12)
        if r.status_code == 200 and r.content[:4] == b"%PDF":
            txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
            return {m.group(1).strip(): float(m.group(2)) for l in txt.splitlines() if (m := re.search(r"([A-Za-z][A-Za-z0-9\s\.\&\-\(\)\,]+?)\s+(\d{1,2}\.\d{2})\s*$", l.strip()))}
    except Exception: pass
    return {}

@st.cache_data(ttl=86400, show_spinner=False)
def get_csv(fn):
    if not fn: return {}
    b1 = "".join(map(chr,[104,116,116,112,115,58,47,47,119,119,119,46,110,105,102,116,121,105,110,100,105,99,101,115,46,99,111,109,47,73,110,100,101,120,67,111,110,115,116,105,116,117,101,110,116,47]))
    b2 = "".join(map(chr,[104,116,116,112,115,58,47,47,110,115,101,97,114,99,104,105,118,101,115,46,110,115,101,105,110,100,105,97,46,99,111,109,47,99,111,110,116,101,110,116,47,105,110,100,105,99,101,115,47]))
    for b in [b1, b2]:
        try:
            r = requests.get(f"{b}{fn}", headers={"User-Agent":"Mozilla/5.0"}, timeout=8)
            if r.status_code == 200 and "Symbol" in r.text:
                d = pd.read_csv(io.StringIO(r.text))
                return {_nm(row["Company Name"]): str(row["Symbol"]).strip().upper() for _, row in d.iterrows()}
        except Exception: continue
    return {}

@st.cache_data(ttl=86400, show_spinner=False)
def get_ff_w(syms):
    out = {}
    for s in syms:
        try:
            tk = yf.Ticker(f"{s}.NS"); fi, inf = tk.fast_info, tk.info or {}
            lp, ff = float(getattr(fi,"last_price",0) or 0), float(inf.get("floatShares") or getattr(fi,"shares",0) or 0)
            out[s] = (ff * lp) if (ff > 0 and lp > 0) else float(getattr(fi,"market_cap",1e10) or 1e10)
        except Exception: out[s] = 1e10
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

    cmap = get_csv(CSVS.get(sec, ""))
    tsyms = list(cmap.values()) if cmap else _GROUPS.get(sec, "").split()
    if not tsyms: st.warning(f"No stocks for {sec}."); return

    with st.spinner(f"Loading {sec}..."):
        sub = dl.candle_df(dl.get_hist(tuple(f"{s}.NS" for s in tsyms[:50])), 3, 2, 3)
    if sub is None or sub.empty: st.warning("No live data."); return

    nmap, raw_pdf, fs = {**ALIAS, **cmap}, get_pdf(PDFS.get(sec, "")), {}
    for cn, wt in raw_pdf.items():
        nc = _nm(cn)
        if nc in nmap: fs[nmap[nc]] = wt
        else:
            for k, sym in nmap.items():
                if nc and k and (nc in k or k in nc): fs[sym] = wt; break

    if len(fs) >= 5:
        rem_s = [s for s in sub["Stock"] if s not in fs]
        each = round(max(0.0, 100.0 - sum(fs.values())) / max(len(rem_s), 1), 2)
        sub["Wt %"] = sub["Stock"].map(lambda s: fs.get(s, each)).round(2)
        tag = "✅ Exact NSE Factsheet Weightage"
    else:
        sub["Wt %"] = sub["Stock"].map(get_ff_w(tuple(sub["Stock"].tolist()))).fillna(1.0).round(2)
        tag = "✅ Live Free-Float Weightage"

    sub = sub[sub["Wt %"] > 0].sort_values("Wt %", ascending=False)
    kws = KWS.get(sec, [])
    w50 = sum(v for k, v in get_pdf("ind_nifty50.pdf").items() if any(w in k.lower() for w in kws))
    w500 = sum(v for k, v in get_pdf("ind_nifty500.pdf").items() if any(w in k.lower() for w in kws))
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
        
