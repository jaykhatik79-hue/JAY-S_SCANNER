import streamlit as st
import yfinance as yf
import pandas as pd
import requests, io, os, re

def clean_syms(txt):
    out, seen = [], set()
    for t in re.split(r'[,\n\r\t]+', txt):
        s = t.strip().upper().replace("NSE:","").replace("BSE:","").replace("-EQ","").replace(".NS","").strip()
        if s and s not in seen: seen.add(s); out.append(s)
    return out

@st.cache_data(ttl=86400)
def get_n500():
    if os.path.exists("ind_nifty500list.csv"):
        df = pd.read_csv("ind_nifty500list.csv")[["Symbol","Industry"]]
        df["Ticker"] = df["Symbol"].str.strip() + ".NS"
        return df
    for u in ["https://githubusercontent.com","https://nseindia.com"]:
        try:
            r = requests.get(u, headers={"User-Agent":"Mozilla/5.0"}, timeout=10)
            if r.status_code == 200 and "Symbol" in r.text:
                df = pd.read_csv(io.StringIO(r.text))[["Symbol","Industry"]]
                df["Ticker"] = df["Symbol"].str.strip() + ".NS"
                return df
        except Exception: continue
    df = pd.DataFrame([("RELIANCE","Energy"),("TCS","IT"),("HDFCBANK","Finance"),("INFY","IT"),("SBIN","Finance"),("TRENT","Retail"),("BEL","Defence"),("HAL","Defence")], columns=["Symbol","Industry"])
    df["Ticker"] = df["Symbol"] + ".NS"
    return df

def load_wl():
    p = {"Jay (300 Watchlist)":"RELIANCE, TCS, HDFCBANK, SBIN, INFY, TRENT, BEL, HAL","Friend 1":"ICICIBANK, AXISBANK, KOTAKBANK, BAJFINANCE, MARUTI","Friend 2":"SUNPHARMA, CIPLA, DRREDDY, LUPIN, DIVISLAB","Friend 3":"NTPC, POWERGRID, COALINDIA, ONGC, TATASTEEL","Friend 4":"LT, SIEMENS, ABB, CUMMINSIND, BHEL","Friend 5":"BHARTIARTL, TITAN, ASIANPAINT, ULTRACEMCO, NESTLEIND"}
    if os.path.exists("watchlists.txt"):
        cp = {}
        with open("watchlists.txt","r",encoding="utf-8") as f:
            for line in f:
                if ":" in line:
                    k, v = line.split(":", 1)
                    if k.strip() and v.strip(): cp[k.strip()] = v.strip()
        if cp: return cp
    return p

@st.cache_data(ttl=1800, show_spinner=False)
def get_hist(tickers):
    t_list, dmap = list(tickers), {}
    for i in range(0, len(t_list), 100):
        b = t_list[i:i+100]
        raw = yf.download(b, period="5y", interval="1d", group_by="ticker", progress=False, threads=True)
        for t in b:
            try:
                df = raw.copy() if len(b)==1 else raw[t].copy()
                df = df.dropna(subset=["Close","Open","High","Low"])
                if len(df) >= 30: dmap[t.replace(".NS","")] = df
            except Exception: continue
    return dmap

def candle_df(dmap, cd, cw, cm):
    rows = []
    for sym, df in dmap.items():
        try:
            c = df["Close"]
            cmp, prev = round(float(c.iloc[-1]),2), float(c.iloc[-2])
            va = float(df["Volume"].iloc[-21:-1].mean())
            h1y = float(df["High"].iloc[-252:].max())
            wp = c.resample("W-FRI").last().dropna().pct_change()*100
            wv = [round(float(wp.iloc[-1-k]),2) if len(wp)>k and pd.notna(wp.iloc[-1-k]) else 0.0 for k in range(7)]
            mp = c.resample("ME").last().dropna().pct_change()*100
            mv = [round(float(mp.iloc[-1-k]),2) if len(mp)>k and pd.notna(mp.iloc[-1-k]) else 0.0 for k in range(7)]
            hp = c.resample("6ME").last().dropna().pct_change()*100
            hv = [round(float(hp.iloc[-1-k]),2) if len(hp)>k and pd.notna(hp.iloc[-1-k]) else 0.0 for k in range(3)]
            yp = c.resample("YE").last().dropna().pct_change()*100
            yv = [round(float(yp.iloc[-1-k]),2) if len(yp)>k and pd.notna(yp.iloc[-1-k]) else 0.0 for k in range(4)]
            rows.append({"Stock":sym,"Chart":f"https://dhan.co{sym}","Price":cmp,"Today %":round((cmp-prev)/prev*100,2),"Vol(x)":round(float(df["Volume"].iloc[-1])/va,2) if va>0 else 0.0,"52W High%":round((cmp-h1y)/h1y*100,2),f"Last {cd}D%":round((cmp-float(c.iloc[-1-min(len(c)-1,cd)]))/float(c.iloc[-1-min(len(c)-1,cd)])*100,2),f"Last {cw}W%":round((cmp-float(c.iloc[-1-min(len(c)-1,cw*5)]))/float(c.iloc[-1-min(len(c)-1,cw*5)])*100,2),f"Last {cm}M%":round((cmp-float(c.iloc[-1-min(len(c)-1,cm*21)]))/float(c.iloc[-1-min(len(c)-1,cm*21)])*100,2),"W0%":wv[0],"W-1%":wv[1],"W-2%":wv[2],"W-3%":wv[3],"W-4%":wv[4],"W-5%":wv[5],"W-6%":wv[6],"M0%":mv[0],"M-1%":mv[1],"M-2%":mv[2],"M-3%":mv[3],"M-4%":mv[4],"M-5%":mv[5],"M-6%":mv[6],"HY0 (6M)%":hv[0],"HY-1%":hv[1],"HY-2%":hv[2],"Y0 (1Y)%":yv[0],"Y-1%":yv[1],"Y-2%":yv[2],"Y-3%":yv[3]})
        except Exception: continue
    return pd.DataFrame(rows)
            
