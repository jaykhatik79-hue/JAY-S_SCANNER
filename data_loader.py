import streamlit as st
import yfinance as yf
import pandas as pd
import requests
import io
import os
import re
import json
import base64
import zlib
import time

CFG_FILE = "user_profiles.json"

def clean_syms(txt):
    out, seen = [], set()
    for t in re.split(r'[,\n\r\t]+', txt):
        s = t.strip().upper().replace("NSE:", "").replace("BSE:", "").replace("-EQ", "").replace(".NS", "").strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out

@st.cache_data(ttl=86400)
def get_n500():
    if os.path.exists("ind_nifty500list.csv"):
        df = pd.read_csv("ind_nifty500list.csv")[["Symbol", "Industry"]]
        df["Ticker"] = df["Symbol"].str.strip() + ".NS"
        return df
    urls = [
        "https://githubusercontent.com",
        "https://nseindia.com"
    ]
    for u in urls:
        try:
            r = requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if r.status_code == 200 and "Symbol" in r.text:
                df = pd.read_csv(io.StringIO(r.text))[["Symbol", "Industry"]]
                df["Ticker"] = df["Symbol"].str.strip() + ".NS"
                return df
        except Exception:
            continue
    fb = [("RELIANCE", "Energy"), ("TCS", "IT"), ("HDFCBANK", "Finance"), ("INFY", "IT"), ("SBIN", "Finance"), ("TRENT", "Retail"), ("BEL", "Defence"), ("HAL", "Defence")]
    df = pd.DataFrame(fb, columns=["Symbol", "Industry"])
    df["Ticker"] = df["Symbol"] + ".NS"
    return df

def default_tf_cfgs():
    return {
        "1Y": {"legin": 20.0, "b_rng": 15.0, "b_body": 60, "legout": 45.0, "max_z": 1},
        "6M": {"legin": 15.0, "b_rng": 12.0, "b_body": 60, "legout": 30.0, "max_z": 1},
        "3M": {"legin": 10.0, "b_rng": 9.0,  "b_body": 60, "legout": 20.0, "max_z": 2},
        "1M": {"legin": 7.0,  "b_rng": 6.0,  "b_body": 60, "legout": 14.0, "max_z": 2},
        "1W": {"legin": 4.0,  "b_rng": 4.0,  "b_body": 60, "legout": 8.0,  "max_z": 2},
        "1D": {"legin": 2.0,  "b_rng": 2.5,  "b_body": 60, "legout": 4.0,  "max_z": 3}
    }

def default_profiles():
    gcfg = {"max_b": 3, "min_vol": 1.0, "fresh": "100% Untested", "ema": "Off", "near": 3.5, "gap": False}
    return {
        "Jay": {"stocks": "RELIANCE, TCS, HDFCBANK, SBIN, INFY, TRENT, BEL, HAL", "g": gcfg, "tfs": default_tf_cfgs()},
        "Friend 1": {"stocks": "ICICIBANK, AXISBANK, KOTAKBANK, BAJFINANCE, MARUTI", "g": gcfg, "tfs": default_tf_cfgs()},
        "Friend 2": {"stocks": "SUNPHARMA, CIPLA, DRREDDY, LUPIN, DIVISLAB", "g": gcfg, "tfs": default_tf_cfgs()},
        "Friend 3": {"stocks": "NTPC, POWERGRID, COALINDIA, ONGC, TATASTEEL", "g": gcfg, "tfs": default_tf_cfgs()},
        "Friend 4": {"stocks": "LT, SIEMENS, ABB, CUMMINSIND, BHEL", "g": gcfg, "tfs": default_tf_cfgs()},
        "Friend 5": {"stocks": "BHARTIARTL, TITAN, ASIANPAINT, ULTRACEMCO, NESTLEIND", "g": gcfg, "tfs": default_tf_cfgs()}
    }

def load_cloud_profiles():
    try:
        qp = st.query_params.get("cfg", "")
        if qp:
            raw = zlib.decompress(base64.urlsafe_b64decode(qp.encode("utf-8"))).decode("utf-8")
            data = json.loads(raw)
            if data:
                return data
    except Exception:
        pass
    if os.path.exists(CFG_FILE):
        try:
            with open(CFG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default_profiles()

def save_cloud_profiles(profiles_dict):
    try:
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump(profiles_dict, f, indent=2)
    except Exception:
        pass
    try:
        comp = zlib.compress(json.dumps(profiles_dict, separators=(",", ":")).encode("utf-8"))
        st.query_params["cfg"] = base64.urlsafe_b64encode(comp).decode("utf-8")
    except Exception:
        pass
    return True, "Saved"

@st.cache_data(ttl=1800, show_spinner=False)
def get_hist(tickers):
    t_list, dmap = list(tickers), {}
    for i in range(0, len(t_list), 100):
        b = t_list[i:i + 100]
        raw = None
        for _ in range(3):
            try:
                raw = yf.download(b, period="max", interval="1d", group_by="ticker", progress=False, threads=True)
                if raw is not None and not raw.empty:
                    break
            except Exception:
                time.sleep(1.5)
        if raw is None or raw.empty:
            continue
        for t in b:
            try:
                df = raw.copy() if len(b) == 1 else raw[t].copy()
                df = df.dropna(subset=["Close", "Open", "High", "Low"])
                if len(df) >= 30:
                    dmap[t.replace(".NS", "")] = df
            except Exception:
                continue
    return dmap

def candle_df(dmap, cd, cw, cm):
    rows = []
    for sym, df in dmap.items():
        try:
            c = df["Close"]
            cmp, prev = round(float(c.iloc[-1]), 2), float(c.iloc[-2])
            va = float(df["Volume"].iloc[-21:-1].mean())
            h1y = float(df["High"].iloc[-252:].max())

            wp = c.resample("W-FRI").last().dropna().pct_change() * 100
            wv = [round(float(wp.iloc[-1 - k]), 2) if len(wp) > k and pd.notna(wp.iloc[-1 - k]) else 0.0 for k in range(7)]

            mp = c.resample("ME").last().dropna().pct_change() * 100
            mv = [round(float(mp.iloc[-1 - k]), 2) if len(mp) > k and pd.notna(mp.iloc[-1 - k]) else 0.0 for k in range(7)]

            hp = c.resample("6ME").last().dropna().pct_change() * 100
            hv = [round(float(hp.iloc[-1 - k]), 2) if len(hp) > k and pd.notna(hp.iloc[-1 - k]) else 0.0 for k in range(3)]

            yp = c.resample("YE").last().dropna().pct_change() * 100
            yv = [round(float(yp.iloc[-1 - k]), 2) if len(yp) > k and pd.notna(yp.iloc[-1 - k]) else 0.0 for k in range(4)]

            rows.append({
                "Stock": sym,
                "Chart": "https://dhan.co",
                "Price": cmp,
                "Today %": round((cmp - prev) / prev * 100, 2),
                "Vol(x)": round(float(df["Volume"].iloc[-1]) / va, 2) if va > 0 else 0.0,
                "52W High%": round((cmp - h1y) / h1y * 100, 2),
                f"Last {cd}D%": round((cmp - float(c.iloc[-1 - min(len(c) - 1, cd)])) / float(c.iloc[-1 - min(len(c) - 1, cd)]) * 100, 2),
                f"Last {cw}W%": round((cmp - float(c.iloc[-1 - min(len(c) - 1, cw * 5)])) / float(c.iloc[-1 - min(len(c) - 1, cw * 5)]) * 100, 2),
                f"Last {cm}M%": round((cmp - float(c.iloc[-1 - min(len(c) - 1, cm * 21)])) / float(c.iloc[-1 - min(len(c) - 1, cm * 21)]) * 100, 2),
                "W0%": wv[0], "W-1%": wv[1], "W-2%": wv[2], "W-3%": wv[3], "W-4%": wv[4], "W-5%": wv[5], "W-6%": wv[6],
                "M0%": mv[0], "M-1%": mv[1], "M-2%": mv[2], "M-3%": mv[3], "M-4%": mv[4], "M-5%": mv[5], "M-6%": mv[6],
                "HY0 (6M)%": hv[0], "HY-1%": hv[1], "HY-2%": hv[2],
                "Y0 (1Y)%": yv[0], "Y-1%": yv[1], "Y-2%": yv[2], "Y-3%": yv[3]
            })
        except Exception:
            continue
    return pd.DataFrame(rows)
    
