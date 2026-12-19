import streamlit as st, pandas as pd, numpy as np, yfinance as yf, requests, re
from cloud_sync import *
from sector_db import *

@st.cache_data(ttl=3600, show_spinner=False)
def get_live_sector_weights(sectors_tuple):
    live_wt = {}
    if not sectors_tuple: return live_wt
    try:
        s = requests.Session()
        h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "application/json"}
        s.get("https://nseindia.com", headers=h, timeout=4)
        for sec in sectors_tuple:
            if sec in ALL_IDX_NAMES:
                r = s.get(f"https://nseindia.com{requests.utils.quote(sec)}", headers=h, timeout=4).json()
                items = [x for x in r.get("data", []) if x.get("symbol") != sec and float(x.get("ffmc", 0)) > 0]
                tot_ffmc = sum(float(x["ffmc"]) for x in items)
                if tot_ffmc > 0:
                    for x in items: live_wt[(sec, x["symbol"].upper())] = round(float(x["ffmc"]) / tot_ffmc * 100.0, 2)
    except Exception: pass
    return live_wt

def clean_syms(txt):
    return list(dict.fromkeys([s.strip().upper() for s in str(txt).replace("\n", ",").split(",") if s.strip()]))

def to_yf_ticker(sym):
    s = str(sym).strip().upper()
    return REAL_IDX[s] if s in REAL_IDX else (f"__SYN__{s}" if s in SYN_IDX else (s if s.endswith(".NS") or s.startswith("^") else f"{s}.NS"))

def disp_name(tk):
    return tk.replace("__SYN__", "") if str(tk).startswith("__SYN__") else REV_IDX.get(tk, tk.replace(".NS", ""))

def _nse_live_indices():
    out = {}
    try:
        s = requests.Session()
        h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "application/json"}
        s.get("https://nseindia.com", headers=h, timeout=4)
        r = s.get("https://nseindia.com", headers=h, timeout=5).json()
        out = {item["index"].upper(): float(item["last"]) for item in r.get("data", []) if "index" in item and "last" in item}
    except Exception: pass
    gf_all = {**GF_IDX, "NIFTY FIN SERVICE": "NIFTY_FIN_SERVICE"}
    for sec, gf_sym in gf_all.items():
        if sec not in out:
            try:
                html = requests.get(f"https://google.com{gf_sym}:INDEXNSE", headers={"User-Agent": "Mozilla/5.0"}, timeout=4).text
                m = re.search(r'data-last-price="([\d.]+)"', html)
                if m: out[sec] = float(m.group(1))
            except Exception: continue
    return out

def _dl_batch(t_list):
    res = {}
    if not t_list: return res
    try:
        raw = yf.download(t_list, period="5y", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
        for tk in t_list:
            try:
                df_s = raw[tk].dropna(how="all") if isinstance(raw.columns, pd.MultiIndex) else raw.dropna(how="all")
                if not df_s.empty and len(df_s) >= 5: res[tk] = df_s[["Open","High","Low","Close","Volume"]].copy()
            except Exception: continue
    except Exception: pass
    return res

@st.cache_data(ttl=900, show_spinner=False)
def get_hist(tickers):
    out = {}
    t_list = list(dict.fromkeys(tickers))
    if not t_list: return out
    syn_secs = [t.replace("__SYN__", "") for t in t_list if str(t).startswith("__SYN__")]
    real_tks = [t for t in t_list if not str(t).startswith("__SYN__")]
    idx_tks = [t for t in real_tks if str(t).startswith("^")]
    stk_tks = [t for t in real_tks if not str(t).startswith("^")]
    for tk, df_s in {**_dl_batch(idx_tks), **_dl_batch(stk_tks)}.items(): out[disp_name(tk)] = df_s
    need_syn = list(dict.fromkeys(syn_secs + [disp_name(tk) for tk in idx_tks if disp_name(tk) not in out]))
    if need_syn:
        nse_px = _nse_live_indices()
        b_map = {**SEC_STOCKS, "NIFTY FIN SERVICE": ["HDFCBANK","ICICIBANK","BAJFINANCE","SBIN","KOTAKBANK","AXISBANK"]}
        b_data = _dl_batch(list({f"{s}.NS" for sec in need_syn for s in b_map.get(sec, [])[:6]}))
        fallback_px = {**SYN_IDX, "NIFTY FIN SERVICE": 26500.0}
        for sec in need_syn:
            dfs = [b_data[f"{s}.NS"] / b_data[f"{s}.NS"]["Close"].iloc[-1] for s in b_map.get(sec, [])[:6] if b_data.get(f"{s}.NS") is not None and len(b_data[f"{s}.NS"]) >= 5]
            if dfs:
                comb = (sum(dfs) / len(dfs)).dropna()
                anchor = nse_px.get(sec, fallback_px.get(sec, 20000.0))
                for col in ["Open","High","Low","Close"]: comb[col] = comb[col] * anchor
                out[sec] = comb
    return out

def _pct_series(s, n):
    return [(((s.iloc[-1-i] - s.iloc[-2-i]) / s.iloc[-2-i] * 100.0) if (len(s) > i + 1 and s.iloc[-2-i] != 0) else 0.0) for i in range(n + 1)]

def candle_df(dmap, cd=3, cw=2, cm=3):
    rows = []
    for sym, df in dmap.items():
        try:
            df = df.dropna(subset=["Close"])
            if len(df) < 5: continue
            idx = pd.to_datetime(df.index)
            c_d, c_w = df["Close"], df.groupby(idx.to_period("W-SUN"))["Close"].last()
            c_m, c_q = df.groupby(idx.year * 12 + idx.month)["Close"].last(), df.groupby(idx.year * 4 + (idx.month - 1) // 3)["Close"].last()
            c_hy, c_y = df.groupby(idx.year * 2 + (idx.month - 1) // 6)["Close"].last(), df.groupby(idx.year)["Close"].last()
            d_p, w_p, m_p, q_p, hy_p, y_p = _pct_series(c_d, 10), _pct_series(c_w, 6), _pct_series(c_m, 6), _pct_series(c_q, 6), _pct_series(c_hy, 6), _pct_series(c_y, 6)
            cmp = float(c_d.iloc[-1])
            hi52 = float(df["High"].iloc[-252:].max()) if len(df) >= 10 else cmp
            vol_avg = float(df["Volume"].iloc[-21:-1].mean()) if len(df) > 21 else float(df["Volume"].mean())
            vol_x = (float(df["Volume"].iloc[-1]) / vol_avg) if vol_avg > 0 else 1.0
            row = {"Stock": sym, "Sector": sym if sym in ALL_IDX_NAMES else ALL_SEC_MAP.get(sym, "NIFTY 500"), "Price": cmp, "Vol(x)": vol_x, "52W High%": ((cmp - hi52) / hi52 * 100.0) if hi52 > 0 else 0.0}
            for i in range(11): row[f"D{i if i==0 else -i}%"] = d_p[i]
            for i in range(7):
                row[f"W{i if i==0 else -i}%"], row[f"M{i if i==0 else -i}%"], row[f"Q{i if i==0 else -i}%"], row[f"HY{i if i==0 else -i}%"], row[f"Y{i if i==0 else -i}%"] = w_p[i], m_p[i], q_p[i], hy_p[i], y_p[i]
            row[f"Last {cd}D%"] = ((c_d.iloc[-1] - c_d.iloc[-1 - cd]) / c_d.iloc[-1 - cd] * 100.0) if len(c_d) > cd else 0.0
            row[f"Last {cw}W%"] = ((c_w.iloc[-1] - c_w.iloc[-1 - cw]) / c_w.iloc[-1 - cw] * 100.0) if len(c_w) > cw else 0.0
            row[f"Last {cm}M%"] = ((c_m.iloc[-1] - c_m.iloc[-1 - cm]) / c_m.iloc[-1 - cm] * 100.0) if len(c_m) > cm else 0.0
            rows.append(row)
        except Exception: continue
    return pd.DataFrame(rows)
    
