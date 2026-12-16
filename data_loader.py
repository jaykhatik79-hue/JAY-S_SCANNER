import streamlit as st, yfinance as yf, pandas as pd
import requests, io, os, re, time, json, random, string
from websocket import create_connection
from sector_map import SEC_IDX, get_sym_sector, to_yf_ticker, from_yf_ticker
from cloud_sync import *

def clean_syms(txt):
    out, seen = [], set()
    for t in re.split(r'[,\n\r\t]+', txt):
        s = t.strip().upper().replace("NSE:", "").replace("BSE:", "").replace("-EQ", "").replace(".NS", "").strip()
        if s and s not in seen: seen.add(s); out.append(s)
    return out

@st.cache_data(ttl=86400)
def get_n500(_v=3):
    if os.path.exists("ind_nifty500list.csv"):
        df = pd.read_csv("ind_nifty500list.csv")[["Symbol", "Industry"]]
        df["Ticker"] = df["Symbol"].str.strip() + ".NS"; return df
    u1 = "".join(map(chr, [104,116,116,112,115,58,47,47,114,97,119,46,103,105,116,104,117,98,117,115,101,114,99,111,110,116,101,110,116,46,99,111,109,47,107,112,114,111,104,105,116,104,47,110,115,101,45,115,116,111,99,107,45,100,97,116,97,47,109,97,115,116,101,114,47,105,110,100,95,110,105,102,116,121,53,48,48,108,105,115,116,46,99,115,118]))
    u2 = "".join(map(chr, [104,116,116,112,115,58,47,47,110,115,101,97,114,99,104,105,118,101,115,46,110,115,101,105,110,100,105,97,46,99,111,109,47,99,111,110,116,101,110,116,47,105,110,100,105,99,101,115,47,105,110,100,95,110,105,102,116,121,53,48,48,108,105,115,116,46,99,115,118]))
    for u in [u1, u2]:
        try:
            r = requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
            if r.status_code == 200 and "Symbol" in r.text:
                df = pd.read_csv(io.StringIO(r.text))[["Symbol", "Industry"]]
                df["Ticker"] = df["Symbol"].str.strip() + ".NS"; return df
        except Exception: continue
    df = pd.DataFrame([("RELIANCE","Oil & Gas"),("TCS","IT"),("HDFCBANK","Bank"),("INFY","IT"),("SBIN","PSU Bank"),("TRENT","Retail"),("BEL","Defence"),("HAL","Defence")], columns=["Symbol","Industry"])
    df["Ticker"] = df["Symbol"] + ".NS"; return df

def _tv_msg(func, args):
    p = json.dumps({"m": func, "p": args}, separators=(",", ":"))
    return f"~m~{len(p)}~m~{p}"

def _fetch_tv_batch(syms, bars=3500):
    out = {}
    if not syms: return out
    ws_u = "".join(map(chr,[119,115,115,58,47,47,100,97,116,97,46,116,114,97,100,105,110,103,118,105,101,119,46,99,111,109,47,115,111,99,107,101,116,46,105,111,47,119,101,98,115,111,99,107,101,116]))
    org = "".join(map(chr,[104,116,116,112,115,58,47,47,105,110,46,116,114,97,100,105,110,103,118,105,101,119,46,99,111,109]))
    try:
        ws = create_connection(ws_u, header={"Origin": org, "User-Agent": "Mozilla/5.0"}, timeout=10)
        cs = "cs_" + "".join(random.choices(string.ascii_lowercase, k=12))
        ws.send(_tv_msg("set_auth_token", ["unauthorized_user_token"]))
        ws.send(_tv_msg("chart_create_session", [cs, ""]))
        for idx, sym in enumerate(syms):
            sid, scid = f"sds_sym_{idx}", f"sds_{idx}"
            ws.send(_tv_msg("resolve_symbol", [cs, sid, f'={{"symbol":"NSE:{sym}","adjustment":"splits"}}']))
            ws.send(_tv_msg("create_series", [cs, scid, "s1", sid, "1D", bars, ""]))
            raw_txt = ""
            t0 = time.time()
            while time.time() - t0 < 4.5:
                chunk = ws.recv()
                raw_txt += chunk
                if "series_completed" in chunk or "symbol_error" in chunk: break
            pts = re.findall(r'\{"i":\d+,"v":\[([\d\.eE\+\-,]+)\]\}', raw_txt)
            if pts:
                rows = [list(map(float, p.split(",")[:6])) for p in pts]
                df = pd.DataFrame(rows, columns=["ts","Open","High","Low","Close","Volume"])
                df.index = pd.to_datetime(df["ts"], unit="s")
                df = df[["Open","High","Low","Close","Volume"]].sort_index()
                if len(df) >= 30: out[sym] = df
        ws.close()
    except Exception: pass
    return out

@st.cache_data(ttl=900, show_spinner=False)
def get_hist(tickers):
    syms = [from_yf_ticker(t) for t in tickers]
    dmap = _fetch_tv_batch(syms, bars=3500)
    rem = [to_yf_ticker(s) for s in syms if s not in dmap]
    for i in range(0, len(rem), 100):
        b, raw = rem[i:i + 100], None
        for _ in range(2):
            try:
                raw = yf.download(b, period="max", interval="1d", group_by="ticker", auto_adjust=False, actions=True, progress=False, threads=True)
                if raw is not None and not raw.empty: break
            except Exception: time.sleep(0.8)
        if raw is None or raw.empty: continue
        for t in b:
            try:
                df = (raw.copy() if len(b) == 1 else raw[t].copy()).dropna(subset=["Close", "Open", "High", "Low"])
                if "Stock Splits" in df.columns:
                    sp = df["Stock Splits"].replace(0, 1.0).fillna(1.0)
                    cum_sp = sp.iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
                    for col in ["Open", "High", "Low", "Close"]: df[col] = df[col] / cum_sp
                if len(df) >= 30: dmap[from_yf_ticker(t)] = df
            except Exception: continue
    return dmap

def _res_7(c, rule):
    p = c.resample(rule).last().dropna().pct_change() * 100
    return [round(float(p.iloc[-1 - k]), 2) if len(p) > k and pd.notna(p.iloc[-1 - k]) else 0.0 for k in range(7)]

def candle_df(dmap, cd, cw, cm):
    rows, n5 = [], get_n500().set_index("Symbol")["Industry"].to_dict()
    for sym, df in dmap.items():
        try:
            c = df["Close"]
            cmp, prev, va, h1y = round(float(c.iloc[-1]), 2), float(c.iloc[-2]), float(df["Volume"].iloc[-21:-1].mean()), float(df["High"].iloc[-252:].max())
            dp, sec_nm = c.pct_change() * 100, get_sym_sector(sym, n5.get(sym, ""))
            wv, mv, qv, hv, yv = _res_7(c, "W-FRI"), _res_7(c, "ME"), _res_7(c, "QE"), _res_7(c, "6ME"), _res_7(c, "YE")
            row = {"Stock": sym, "Sector": sec_nm, "Price": cmp, "Today %": round((cmp - prev) / prev * 100, 2), "Vol(x)": round(float(df["Volume"].iloc[-1]) / va, 2) if va > 0 else 0.0, "52W High%": round((cmp - h1y) / h1y * 100, 2), f"Last {cd}D%": round((cmp - float(c.iloc[-1 - min(len(c) - 1, cd)])) / float(c.iloc[-1 - min(len(c) - 1, cd)]) * 100, 2), f"Last {cw}W%": round((cmp - float(c.iloc[-1 - min(len(c) - 1, cw * 5)])) / float(c.iloc[-1 - min(len(c) - 1, cw * 5)]) * 100, 2), f"Last {cm}M%": round((cmp - float(c.iloc[-1 - min(len(c) - 1, cm * 21)])) / float(c.iloc[-1 - min(len(c) - 1, cm * 21)]) * 100, 2)}
            for k in range(11): row[f"D{'0' if k == 0 else f'-{k}'}%"] = round(float(dp.iloc[-1 - k]), 2) if len(dp) > k and pd.notna(dp.iloc[-1 - k]) else 0.0
            for k in range(7):
                s = "0" if k == 0 else f"-{k}"
                row[f"W{s}%"], row[f"M{s}%"], row[f"Q{s}%"], row[f"HY{s}%"], row[f"Y{s}%"] = wv[k], mv[k], qv[k], hv[k], yv[k]
            rows.append(row)
        except Exception: continue
    return pd.DataFrame(rows)
    
