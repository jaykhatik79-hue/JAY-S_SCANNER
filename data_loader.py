import streamlit as st, yfinance as yf, pandas as pd
import requests, io, os, re, time
from sector_map import (
    SEC_IDX, get_sym_sector, to_yf_ticker, from_yf_ticker
)
from cloud_sync import *

def clean_syms(txt):
    out, seen = [], set()
    for t in re.split(r'[,\n\r\t]+', txt):
        s = (
            t.strip().upper().replace("NSE:", "")
            .replace("BSE:", "").replace("-EQ", "")
            .replace(".NS", "").strip()
        )
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out

@st.cache_data(ttl=86400)
def get_n500(_v=2):
    if os.path.exists("ind_nifty500list.csv"):
        df = pd.read_csv("ind_nifty500list.csv")[["Symbol","Industry"]]
        df["Ticker"] = df["Symbol"].str.strip() + ".NS"
        return df
    u1 = "".join(map(chr, [
        104,116,116,112,115,58,47,47,114,97,119,46,103,105,116,
        104,117,98,117,115,101,114,99,111,110,116,101,110,116,46,
        99,111,109,47,107,112,114,111,104,105,116,104,47,110,115,
        101,45,115,116,111,99,107,45,100,97,116,97,47,109,97,115,
        116,101,114,47,105,110,100,95,110,105,102,116,121,53,48,
        48,108,105,115,116,46,99,115,118
    ]))
    u2 = "".join(map(chr, [
        104,116,116,112,115,58,47,47,110,115,101,97,114,99,104,
        105,118,101,115,46,110,115,101,105,110,100,105,97,46,99,
        111,109,47,99,111,110,116,101,110,116,47,105,110,100,105,
        99,101,115,47,105,110,100,95,110,105,102,116,121,53,48,
        48,108,105,115,116,46,99,115,118
    ]))
    for u in [u1, u2]:
        try:
            r = requests.get(u, headers={"User-Agent":"Mozilla/5.0"}, timeout=12)
            if r.status_code == 200 and "Symbol" in r.text:
                df = pd.read_csv(io.StringIO(r.text))[["Symbol","Industry"]]
                df["Ticker"] = df["Symbol"].str.strip() + ".NS"
                return df
        except Exception:
            continue
    df = pd.DataFrame([
        ("RELIANCE","Oil & Gas"),("TCS","IT"),("HDFCBANK","Bank"),
        ("INFY","IT"),("SBIN","PSU Bank"),("TRENT","Retail"),
        ("BEL","Defence"),("HAL","Defence")
    ], columns=["Symbol","Industry"])
    df["Ticker"] = df["Symbol"] + ".NS"
    return df

@st.cache_data(ttl=1800, show_spinner=False)
def get_hist(tickers):
    t_list, dmap = list(tickers), {}
    for i in range(0, len(t_list), 100):
        b, raw = t_list[i:i + 100], None
        for _ in range(3):
            try:
                raw = yf.download(
                    b, period="max", interval="1d",
                    group_by="ticker", progress=False, threads=True
                )
                if raw is not None and not raw.empty:
                    break
            except Exception:
                time.sleep(1.5)
        if raw is None or raw.empty:
            continue
        for t in b:
            try:
                df = (raw.copy() if len(b) == 1 else raw[t].copy())
                df = df.dropna(subset=["Close", "Open", "High", "Low"])
                if len(df) >= 30:
                    dmap[from_yf_ticker(t)] = df
            except Exception:
                continue
    return dmap

def _res_7(c, rule):
    p = c.resample(rule).last().dropna().pct_change() * 100
    return [
        round(float(p.iloc[-1 - k]), 2)
        if len(p) > k and pd.notna(p.iloc[-1 - k]) else 0.0
        for k in range(7)
    ]

def candle_df(dmap, cd, cw, cm):
    rows = []
    n5 = get_n500().set_index("Symbol")["Industry"].to_dict()
    dhan_tv = "".join(map(chr, [
        104,116,116,112,115,58,47,47,116,118,46,100,104,97,110,46,
        99,111,47,63,115,121,109,98,111,108,61,78,83,69,37,51,65
    ]))
    for sym, df in dmap.items():
        try:
            c = df["Close"]
            cmp, prev = round(float(c.iloc[-1]), 2), float(c.iloc[-2])
            va = float(df["Volume"].iloc[-21:-1].mean())
            h1y = float(df["High"].iloc[-252:].max())
            dp = c.pct_change() * 100
            sec_nm = get_sym_sector(sym, n5.get(sym, ""))
            wv, mv = _res_7(c, "W-FRI"), _res_7(c, "ME")
            qv, hv, yv = _res_7(c, "QE"), _res_7(c, "6ME"), _res_7(c, "YE")
            i_d = -1 - min(len(c) - 1, cd)
            i_w = -1 - min(len(c) - 1, cw * 5)
            i_m = -1 - min(len(c) - 1, cm * 21)
            row = {
                "Stock": sym, "Chart": f"{dhan_tv}{sym}",
                "Sector": sec_nm,
                "Sec Chart": f"{dhan_tv}{SEC_IDX.get(sec_nm, 'NIFTY')}",
                "Price": cmp,
                "Today %": round((cmp - prev) / prev * 100, 2),
                "Vol(x)": round(float(df["Volume"].iloc[-1]) / va, 2) if va > 0 else 0.0,
                "52W High%": round((cmp - h1y) / h1y * 100, 2),
                f"Last {cd}D%": round((cmp - float(c.iloc[i_d])) / float(c.iloc[i_d]) * 100, 2),
                f"Last {cw}W%": round((cmp - float(c.iloc[i_w])) / float(c.iloc[i_w]) * 100, 2),
                f"Last {cm}M%": round((cmp - float(c.iloc[i_m])) / float(c.iloc[i_m]) * 100, 2)
            }
            for k in range(11):
                lbl = "0" if k == 0 else f"-{k}"
                row[f"D{lbl}%"] = round(float(dp.iloc[-1 - k]), 2) if len(dp) > k and pd.notna(dp.iloc[-1 - k]) else 0.0
            for k in range(7):
                s = "0" if k == 0 else f"-{k}"
                row[f"W{s}%"], row[f"M{s}%"] = wv[k], mv[k]
                row[f"Q{s}%"], row[f"HY{s}%"], row[f"Y{s}%"] = qv[k], hv[k], yv[k]
            rows.append(row)
        except Exception:
            continue
    return pd.DataFrame(rows)
    
