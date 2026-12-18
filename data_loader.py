import streamlit as st, pandas as pd, numpy as np, yfinance as yf
from cloud_sync import *

IDX_MAP = {
    "NIFTY 50": "^NSEI",
    "NIFTY BANK": "^NSEBANK",
    "NIFTY IT": "^CNXIT",
    "NIFTY AUTO": "^CNXAUTO",
    "NIFTY PHARMA": "^CNXPHARMA",
    "NIFTY FMCG": "^CNXFMCG",
    "NIFTY METAL": "^CNXMETAL",
    "NIFTY ENERGY": "^CNXENERGY",
    "NIFTY REALTY": "^CNXREALTY",
    "NIFTY INFRA": "^CNXINFRA",
    "NIFTY MEDIA": "^CNXMEDIA",
    "NIFTY PSU BANK": "^CNXPSUBANK",
    "NIFTY PVT BANK": "PVTBANIETF.NS",
    "NIFTY FIN SERVICE": "FINIETF.NS",
    "NIFTY CONSUMPTION": "^CNXCONSUM",
    "NIFTY HEALTHCARE": "HEALTHY.NS",
    "NIFTY OIL & GAS": "OILIETF.NS",
    "NIFTY CHEMICALS": "SRF.NS",
    "NIFTY DEFENCE": "MODEFENCE.NS",
    "NIFTY COMMODITIES": "^CNXCMDT",
    "NIFTY CPSE": "CPSEETF.NS",
    "NIFTY PSE": "^CNXPSE",
    "NIFTY MNC": "^CNXMNC",
    "NIFTY SERVICE": "^CNXSERVICE",
    "NIFTY CONSUMER DURABLES": "CONSUMBEES.NS",
    "NIFTY CAPITAL MARKETS": "BSE.NS",
}
REV_IDX = {v: k for k, v in IDX_MAP.items()}

SEC_STOCKS = {
    "NIFTY IT": ["TCS","INFY","HCLTECH","WIPRO","TECHM","LTIM","PERSISTENT","COFORGE","MPHASIS","KPITTECH"],
    "NIFTY BANK": ["HDFCBANK","ICICIBANK","SBIN","KOTAKBANK","AXISBANK","INDUSINDBK","BANKBARODA","PNB","CANBK","FEDERALBNK","IDFCFIRSTB","AUBANK"],
    "NIFTY AUTO": ["MARUTI","M&M","TATAMOTORS","BAJAJ-AUTO","EICHERMOT","HEROMOTOCO","TVSMOTOR","ASHOKLEY","BHARATFORG","BALKRISIND","MRF","MOTHERSON"],
    "NIFTY PHARMA": ["SUNPHARMA","CIPLA","DRREDDY","DIVISLAB","LUPIN","AUROPHARMA","TORNTPHARM","ZYDUSLIFE","ALKEM","BIOCON","GLENMARK","IPCALAB"],
    "NIFTY FMCG": ["HINDUNILVR","ITC","NESTLEIND","BRITANNIA","TATACONSUM","GODREJCP","DABUR","MARICO","COLPAL","VBL","UBL","UNITDSPR"],
    "NIFTY METAL": ["TATASTEEL","JSWSTEEL","HINDALCO","VEDL","ADANIENT","JINDALSTEL","SAIL","NMDC","NATIONALUM","HINDZINC","APLAPOLLO"],
    "NIFTY ENERGY": ["RELIANCE","ONGC","NTPC","POWERGRID","BPCL","IOC","GAIL","TATAPOWER","ADANIPOWER","ADANIGREEN","JSWENERGY","NHPC"],
    "NIFTY REALTY": ["DLF","GODREJPROP","LODHA","OBEROIRLTY","PRESTIGE","PHOENIXLTD","BRIGADE","SOBHA"],
    "NIFTY INFRA": ["LT","ULTRACEMCO","GRASIM","AMBUJACEM","SHREECEM","SIEMENS","ABB","BHEL","CUMMINSIND","ADANIPORTS","INDIGO","GMRINFRA"],
    "NIFTY MEDIA": ["SUNTV","ZEEL","PVRINOX","NAZARA","NETWORK18","TV18BRDCST","SAREGAMA"],
    "NIFTY PSU BANK": ["SBIN","BANKBARODA","PNB","CANBK","UNIONBANK","INDIANB","BANKINDIA","MAHABANK","CENTRALBK","UCOBANK"],
    "NIFTY PVT BANK": ["HDFCBANK","ICICIBANK","KOTAKBANK","AXISBANK","INDUSINDBK","FEDERALBNK","IDFCFIRSTB","AUBANK","BANDHANBNK","RBLBANK"],
    "NIFTY FIN SERVICE": ["BAJFINANCE","BAJAJFINSV","JIOFIN","CHOLAFIN","SHRIRAMFIN","MUTHOOTFIN","SBILIFE","HDFCLIFE","ICICIPRULI","ICICIGI","SBICARD","PFC","RECLTD"],
    "NIFTY CONSUMPTION": ["TITAN","ASIANPAINT","TRENT","DMART","ZOMATO","NAUKRI","INDHOTEL","PAGEIND","JUBLFOOD","HAVELLS"],
    "NIFTY HEALTHCARE": ["APOLLOHOSP","MAXHEALTH","FORTIS","LALPATHLAB","SYNGENE","METROPOLIS","NH","ASTERDM"],
    "NIFTY OIL & GAS": ["RELIANCE","ONGC","BPCL","IOC","HINDPETRO","GAIL","PETRONET","IGL","MGL","GUJGASLTD","ATGL","OIL"],
    "NIFTY CHEMICALS": ["PIDILITIND","SRF","PIIND","UPL","DEEPAKNTR","NAVINFLUOR","TATACHEM","AARTIIND","FLUOROCHEM","ATUL","CLEAN"],
    "NIFTY DEFENCE": ["HAL","BEL","MAZDOCK","COCHINSHIP","BDL","SOLARINDS","DATAPATTNS","PARAS","GRSE"],
    "NIFTY COMMODITIES": ["ULTRACEMCO","GRASIM","AMBUJACEM","ACC","DALBHARAT","JKCEMENT","TATASTEEL","JSWSTEEL","HINDALCO","UPL","PIIND"],
    "NIFTY CPSE": ["NTPC","POWERGRID","ONGC","COALINDIA","BEL","NHPC","SJVN","NBCC","NLCINDIA","IRCTC"],
    "NIFTY PSE": ["HAL","BEL","NTPC","POWERGRID","ONGC","COALINDIA","BHEL","GAIL","PFC","RECLTD","IRFC","RVNL","IRCON"],
    "NIFTY MNC": ["MARUTI","HINDUNILVR","NESTLEIND","BRITANNIA","SIEMENS","ABB","CUMMINSIND","BOSCHLTD","COLPAL","HONAUT","3MINDIA"],
    "NIFTY SERVICE": ["TCS","INFY","HDFCBANK","ICICIBANK","BHARTIARTL","LT","INDIGO","ADANIPORTS","ZOMATO","NAUKRI","IRCTC"],
    "NIFTY CONSUMER DURABLES": ["TITAN","HAVELLS","VOLTAS","BLUESTARCO","DIXON","CROMPTON","WHIRLPOOL","BATAINDIA","KAJARIACER","CENTURYPLY"],
    "NIFTY CAPITAL MARKETS": ["BSE","CDSL","MCX","ANGELONE","CAMS","HDFCAMC","NAM-INDIA","MOTILALOFS","ISEC","360ONE","KFINTECH"],
}
STK_SEC = {st_nm: sec_nm for sec_nm, st_list in SEC_STOCKS.items() for st_nm in st_list}

def clean_syms(txt):
    return list(dict.fromkeys([s.strip().upper() for s in str(txt).replace("\n", ",").split(",") if s.strip()]))

def to_yf_ticker(sym):
    s = str(sym).strip().upper()
    if s in IDX_MAP: return IDX_MAP[s]
    return s if s.endswith(".NS") or s.startswith("^") else f"{s}.NS"

def disp_name(tk):
    return REV_IDX.get(tk, tk.replace(".NS", ""))

@st.cache_data(ttl=900, show_spinner=False)
def get_hist(tickers):
    out = {}
    t_list = list(dict.fromkeys(tickers))
    if not t_list: return out
    try:
        raw = yf.download(t_list, period="5y", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
        for tk in t_list:
            try:
                df_s = raw[tk].dropna(how="all") if isinstance(raw.columns, pd.MultiIndex) else raw.dropna(how="all")
                if not df_s.empty and len(df_s) >= 5:
                    out[disp_name(tk)] = df_s[["Open","High","Low","Close","Volume"]].copy()
            except Exception: continue
    except Exception: pass
    return out

def _pct_series(s, n):
    vals = []
    for i in range(n + 1):
        idx_c = -1 - i
        if len(s) > i + 1 and s.iloc[idx_c - 1] != 0:
            vals.append((s.iloc[idx_c] - s.iloc[idx_c - 1]) / s.iloc[idx_c - 1] * 100.0)
        else:
            vals.append(0.0)
    return vals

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
            row = {"Stock": sym, "Sector": sym if sym in IDX_MAP else STK_SEC.get(sym, "NIFTY"), "Price": cmp, "Vol(x)": vol_x, "52W High%": ((cmp - hi52) / hi52 * 100.0) if hi52 > 0 else 0.0}
            for i in range(11): row[f"D{i if i==0 else -i}%"] = d_p[i]
            for i in range(7):
                row[f"W{i if i==0 else -i}%"], row[f"M{i if i==0 else -i}%"], row[f"Q{i if i==0 else -i}%"], row[f"HY{i if i==0 else -i}%"], row[f"Y{i if i==0 else -i}%"] = w_p[i], m_p[i], q_p[i], hy_p[i], y_p[i]
            row[f"Last {cd}D%"] = ((c_d.iloc[-1] - c_d.iloc[-1 - cd]) / c_d.iloc[-1 - cd] * 100.0) if len(c_d) > cd else 0.0
            row[f"Last {cw}W%"] = ((c_w.iloc[-1] - c_w.iloc[-1 - cw]) / c_w.iloc[-1 - cw] * 100.0) if len(c_w) > cw else 0.0
            row[f"Last {cm}M%"] = ((c_m.iloc[-1] - c_m.iloc[-1 - cm]) / c_m.iloc[-1 - cm] * 100.0) if len(c_m) > cm else 0.0
            rows.append(row)
        except Exception: continue
    return pd.DataFrame(rows)
    
