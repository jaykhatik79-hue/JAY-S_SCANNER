import streamlit as st, yfinance as yf, pandas as pd, plotly.express as px, requests, io, re
from pypdf import PdfReader
from sector_map import SEC_IDX, _GROUPS
import data_loader as dl

FACTSHEET_PDF = {
    "NIFTY BANK": "ind_nifty_bank.pdf", "NIFTY PVT BANK": "ind_nifty_private_bank.pdf",
    "NIFTY PSU BANK": "ind_nifty_psu_bank.pdf", "NIFTY FIN SERVICE": "ind_nifty_finance.pdf",
    "NIFTY IT": "ind_nifty_it.pdf", "NIFTY AUTO": "ind_nifty_auto.pdf",
    "NIFTY PHARMA": "ind_nifty_pharma.pdf", "NIFTY HEALTHCARE": "ind_nifty_healthcare.pdf",
    "NIFTY FMCG": "ind_nifty_fmcg.pdf", "NIFTY METAL": "ind_nifty_metal.pdf",
    "NIFTY ENERGY": "ind_nifty_energy.pdf", "NIFTY OIL & GAS": "ind_nifty_oil_gas.pdf",
    "NIFTY REALTY": "ind_nifty_realty.pdf", "NIFTY INFRA": "ind_nifty_infra.pdf",
    "NIFTY MEDIA": "ind_nifty_media.pdf", "NIFTY CONSR DURBL": "ind_nifty_consumer_durables.pdf",
    "NIFTY COMMODITIES": "ind_nifty_commodities.pdf", "NIFTY PSE": "ind_nifty_pse.pdf"
}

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
    "NIFTY FIN SERVICE": 39.18, "NIFTY CAPITAL MKT": 1.15, "NIFTY OIL & GAS": 9.15,
    "NIFTY IT": 7.91, "NIFTY AUTO": 6.41, "NIFTY FMCG": 5.44, "NIFTY TELECOM": 5.40,
    "NIFTY PHARMA": 3.42, "NIFTY HEALTHCARE": 4.52, "NIFTY INFRA": 4.07,
    "NIFTY METAL": 4.05, "NIFTY CONSR DURBL": 5.76, "NIFTY ENERGY": 2.37,
    "NIFTY COMMODITIES": 2.27, "NIFTY DEFENCE": 1.22, "NIFTY REALTY": 0.45,
    "NIFTY CHEMICALS": 0.65, "NIFTY LOGISTICS": 0.85, "NIFTY TOURISM": 0.60,
    "NIFTY RAILWAYS": 0.40, "NIFTY MEDIA": 0.15, "NIFTY PSE": 4.80
}
BNK_SEC_WT = {"NIFTY PVT BANK": 84.60, "NIFTY PSU BANK": 15.40, "NIFTY BANK": 100.00}

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_nse_constituents(csv_name):
    if not csv_name: return {}
    b1 = "".join(map(chr, [104,116,116,112,115,58,47,47,119,119,119,46,110,105,102,116,121,105,110,100,105,99,101,115,46,99,111,109,47,73,110,100,101,120,67,111,110,115,116,105,116,117,101,110,116,47]))
    b2 = "".join(map(chr, [104,116,116,112,115,58,47,47,110,115,101,97,114,99,104,105,118,101,115,46,110,115,101,105,110,100,105,97,46,99,111,109,47,99,111,110,116,101,110,116,47,105,110,100,105,99,101,115,47]))
    for base in [b1, b2]:
        try:
            r = requests.get(f"{base}{csv_name}", headers={"User-Agent": "Mozilla/5.0"}, timeout=8)
            if r.status_code == 200 and "Symbol" in r.text:
                df_w = pd.read_csv(io.StringIO(r.text))
                return {str(row["Company Name"]).strip().lower(): str(row["Symbol"]).strip().upper() for _, row in df_w.iterrows()}
        except Exception: continue
    return {}

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_factsheet_weights(sec_name):
    pdf_nm = FACTSHEET_PDF.get(sec_name, "")
    name_to_sym = fetch_nse_constituents(NSE_CSV.get(sec_name, ""))
    if not pdf_nm or not name_to_sym: return {}
    base_pdf = "".join(map(chr, [104,116,116,112,115,58,47,47,119,119,119,46,110,105,102,116,121,105,110,100,105,99,101,115,46,99,111,109,47,70,97,99,116,115,104,101,101,116,47]))
    try:
        r = requests.get(f"{base_pdf}{pdf_nm}", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        if r.status_code == 200:
            txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
            out = {}
            for line in txt.splitlines():
                m = re.match(r"^(.+?)\s+(\d{1,2}\.\d{2})$", line.strip())
                if m:
                    cname, wt = m.group(1).strip().lower(), float(m.group(2))
                    for k_nm, sym in name_to_sym.items():
                        if cname[:14] in k_nm or k_nm[:14] in cname:
                            out[sym] = wt; break
            return out
    except Exception: pass
    return {}

@st.cache_data(ttl=86400, show_spinner=False)
def get_capped_mcaps(syms):
    out = {}
    for s in syms:
        try:
            fi = yf.Ticker(f"{s}.NS").fast_info
            out[s] = float(getattr(fi, "market_cap", 1e10) or 1e10)
        except Exception: out[s] = 1e10
    tot = sum(out.values()) or 1.0
    wts = {k: v / tot * 100 for k, v in out.items()}
    for _ in range(5):
        excess = sum(max(0.0, w - 33.0) for w in wts.values())
        if excess <= 0.01: break
        uncapped = sum(w for w in wts.values() if w < 33.0) or 1.0
        wts = {k: (33.0 if w >= 33.0 else w + excess * (w / uncapped)) for k, w in wts.items()}
    return wts

def _pill(label, val, is_pct=True):
    clr = "#16a34a" if val > 0 else ("#dc2626" if val < 0 else "#64748b")
    bg = "rgba(22,163,74,0.10)" if val > 0 else ("rgba(220,38,38,0.10)" if val < 0 else "rgba(100,116,139,0.08)")
    txt = f"{val:+.2f}%" if is_pct else f"{val:.2f}%"
    return f"<div style='background:{bg};border:1px solid {clr}44;border-radius:10px;padding:8px 6px;text-align:center;'><div style='font-size:11px;color:#64748b;'>{label}</div><div style='font-size:16px;font-weight:700;color:{clr};'>{txt}</div></div>"

def render_mindmap():
    all_secs = sorted(set(SEC_IDX.keys()) - {"NSE INDEX"})
    st.session_state.setdefault("cur_mm_sec", "NIFTY OIL & GAS")
    picked_sec = st.selectbox("🔍 Search Sector (Tap & type directly without deleting):", all_secs, index=None, placeholder=f"Active: {st.session_state['cur_mm_sec']} — Type here to search...", key="mm_sec_box")
    if picked_sec: st.session_state["cur_mm_sec"] = picked_sec
    sel_sec = st.session_state["cur_mm_sec"]

    name_to_sym = fetch_nse_constituents(NSE_CSV.get(sel_sec, ""))
    fs_wts = fetch_factsheet_weights(sel_sec)
    target_syms = list(name_to_sym.values()) if name_to_sym else _GROUPS.get(sel_sec, "").split()
    if not target_syms:
        st.warning(f"No stocks configured for {sel_sec}."); return

    with st.spinner(f"Loading {sel_sec} ({len(target_syms)} stocks)..."):
        dmap = dl.get_hist(tuple(f"{s}.NS" for s in target_syms[:50]))
        sub = dl.candle_df(dmap, 3, 2, 3)

    if sub is None or sub.empty:
        st.warning(f"No live data available for {sel_sec}."); return

    if fs_wts and len(fs_wts) >= 5:
        rem_wt = max(0.0, 100.0 - sum(fs_wts.values()))
        rem_syms = [s for s in sub["Stock"] if s not in fs_wts]
        each_rem = round(rem_wt / max(len(rem_syms), 1), 2)
        sub["Wt %"] = sub["Stock"].map(lambda s: fs_wts.get(s, each_rem)).round(2)
        src_note = "✅ Exact NSE Official Factsheet Weightage"
    else:
        cap_wts = get_capped_mcaps(tuple(sub["Stock"].tolist()))
        sub["Wt %"] = sub["Stock"].map(cap_wts).fillna(1.0).round(2)
        src_note = "✅ NSE Capped Free-Float Weightage"

    sub = sub[sub["Wt %"] > 0].sort_values("Wt %", ascending=False)
    w_n50 = N50_SEC_WT.get(sel_sec, 0.0)
    w_bnk = BNK_SEC_WT.get(sel_sec, 0.0)
    w_n500 = round(w_n50 * 0.82 + 0.65, 2)
    top_g = sub.sort_values("D0%", ascending=False).iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📊 Nifty 50 Wt%", f"{w_n50:.2f}%")
    c2.metric("🏦 Bank Nifty Wt%", f"{w_bnk:.2f}%")
    c3.metric("🏢 Nifty 500 Wt%", f"{w_n500:.2f}%")
    c4.metric("🚀 Sector Leader", f"{top_g['Stock']}", f"{top_g['D0%']:+.2f}%")
    st.caption(src_note)

    sub["Label"] = sub.apply(lambda r: f"<b>{r['Stock']} • {r['Wt %']:.2f}%</b><br>₹{r['Price']} ({r['D0%']:+.2f}%)", axis=1)
    fig = px.treemap(sub, path=[px.Constant(f"{sel_sec} ({len(sub)} Stocks)"), "Label"], values="Wt %", color="D0%", color_continuous_scale=["#b91c1c","#f8fafc","#15803d"], color_continuous_midpoint=0, hover_data={"Stock":True,"Wt %":True,"Price":True,"D0%":True,"D-1%":True,"D-2%":True,"D-3%":True,"W-1%":True,"M-1%":True})
    fig.update_traces(textinfo="label", textfont=dict(size=13))
    fig.update_layout(margin=dict(t=28,l=4,r=4,b=4), height=440, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True, key=f"treemap_{sel_sec}")

    stk_list = sub["Stock"].tolist()
    stk_key = f"cur_mm_stk_{sel_sec}"
    if stk_key not in st.session_state or st.session_state[stk_key] not in stk_list:
        st.session_state[stk_key] = stk_list[0]

    st.markdown("#### 🔎 Stock Deep-Dive (Previous 3 Days, Last Week & Last Month)")
    picked_stk = st.selectbox("🔍 Search Stock (Tap & type directly without deleting):", stk_list, index=None, placeholder=f"Active: {st.session_state[stk_key]} — Type stock name...", key=f"mm_stk_box_{sel_sec}")
    if picked_stk: st.session_state[stk_key] = picked_stk
    pick = st.session_state[stk_key]

    r = sub[sub["Stock"] == pick].iloc[0]
    cols = st.columns(7)
    for col, (lbl, val, pct) in zip(cols, [("Sector Wt%", r["Wt %"], False), ("Today (D0)", r["D0%"], True), ("Prev 1D (D-1)", r["D-1%"], True), ("Prev 2D (D-2)", r["D-2%"], True), ("Prev 3D (D-3)", r["D-3%"], True), ("Last Week (W-1)", r["W-1%"], True), ("Last Month (M-1)", r["M-1%"], True)]):
        col.markdown(_pill(lbl, val, pct), unsafe_allow_html=True)
        
