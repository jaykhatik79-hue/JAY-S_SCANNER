import streamlit as st, pandas as pd, numpy as np, yfinance as yf, json, websocket, uuid, random, string, re
from cloud_sync import *

IDX_MAP = {
    "NIFTY 50": ("^NSEI", "NSE:NIFTY"),
    "NIFTY BANK": ("^NSEBANK", "NSE:BANKNIFTY"),
    "NIFTY IT": ("^CNXIT", "NSE:CNXIT"),
    "NIFTY AUTO": ("^CNXAUTO", "NSE:CNXAUTO"),
    "NIFTY PHARMA": ("^CNXPHARMA", "NSE:CNXPHARMA"),
    "NIFTY FMCG": ("^CNXFMCG", "NSE:CNXFMCG"),
    "NIFTY METAL": ("^CNXMETAL", "NSE:CNXMETAL"),
    "NIFTY ENERGY": ("^CNXENERGY", "NSE:CNXENERGY"),
    "NIFTY REALTY": ("^CNXREALTY", "NSE:CNXREALTY"),
    "NIFTY INFRA": ("^CNXINFRA", "NSE:CNXINFRA"),
    "NIFTY MEDIA": ("^CNXMEDIA", "NSE:CNXMEDIA"),
    "NIFTY PSU BANK": ("^CNXPSUBANK", "NSE:CNXPSUBANK"),
    "NIFTY PVT BANK": ("NIFTY_PVT_BANK.NS", "NSE:NIFTYPVTBANK"),
    "NIFTY FIN SERVICE": ("NIFTY_FIN_SERVICE.NS", "NSE:CNXFINANCE"),
    "NIFTY CONSUMPTION": ("^CNXCONSUM", "NSE:CNXCONSUMPTION"),
    "NIFTY HEALTHCARE": ("NIFTY_HEALTHCARE.NS", "NSE:NIFTYHEALTHCARE"),
    "NIFTY OIL & GAS": ("NIFTY_OIL_AND_GAS.NS", "NSE:NIFTYOILGAS"),
    "NIFTY CHEMICALS": ("NIFTY_CHEMICALS.NS", "NSE:NIFTYCHEMICALS"),
    "NIFTY DEFENCE": ("NIFTY_IND_DEFENCE.NS", "NSE:NIFTYINDDEFENCE"),
    "NIFTY COMMODITIES": ("^CNXCMDT", "NSE:CNXCOMMODITIES"),
    "NIFTY CPSE": ("NIFTY_CPSE.NS", "NSE:CPSE"),
    "NIFTY PSE": ("^CNXPSE", "NSE:CNXPSE"),
    "NIFTY MNC": ("^CNXMNC", "NSE:CNXMNC"),
    "NIFTY SERVICE": ("^CNXSERVICE", "NSE:CNXSERVICE"),
    "NIFTY CONSUMER DURABLES": ("NIFTY_CONSR_DURBL.NS", "NSE:NIFTYCONSRDURBL"),
    "NIFTY CAPITAL MARKETS": ("NIFTY_CAPITAL_MKT.NS", "NSE:NIFTYCAPITALMKT"),
}

REV_IDX = {v[0]: k for k, v in IDX_MAP.items()}
TV_IDX = {v[0]: v[1] for k, v in IDX_MAP.items()}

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
    if s in IDX_MAP: return IDX_MAP[s][0]
    return s if s.endswith(".NS") or s.startswith("^") else f"{s}.NS"

def disp_name(tk):
    return REV_IDX.get(tk, tk.replace(".NS", ""))
    def _tv_fetch(tv_sym, bars=1500):
    try:
        ws_u = "".join(map(chr,[119,115,115,58,47,47,100,97,116,97,46,116,114,97,100,105,110,103,118,105,101,119,46,99,111,109,47,115,111,99,107,101,116,46,105,111,47,119,101,98,115,111,99,107,101,116]))
        ws = websocket.create_connection(ws_u, header={"Origin": "https://tradingview.com"}, timeout=5)
        sid = "cs_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
        def send(m, p):
            msg = json.dumps({"m": m, "p": p})
            ws.send(f"~m~{len(msg)}~m~{msg}")
        send("chart_create_session", [sid, ""])
        send("resolve_symbol", [sid, "sds_sym_1", f'={{"symbol":"{tv_sym}","adjustment":"splits"}}'])
        send("create_series", [sid, "sds_1", "s1", "sds_sym_1", "1D", bars, ""])
        rows = []
        for _ in range(40):
            raw = ws.recv()
            for part in re.split(r"~m~\d+~m~", raw):
                if not part or part.startswith("~h~"): continue
                d = json.loads(part)
                if d.get("m") == "timescale_update":
                    for b in d["p"][1].get("sds_1", {}).get("s", []):
                        v = b["v"]
                        rows.append({"Date": pd.to_datetime(v[0], unit="s"), "Open": v[1], "High": v[2], "Low": v[3], "Close": v[4], "Volume": v[5] if len(v) > 5 else 0})
                elif d.get("m") == "series_completed":
                    ws.close()
                    if rows: return pd.DataFrame(rows).set_index("Date").sort_index()
        ws.close()
    except Exception: pass
    return pd.DataFrame()

@st.cache_data(ttl=900, show_spinner=False)
def get_hist(tickers):
    out = {}
    if not tickers: return out
    yf_list, missing_idx = [], []
    for tk in tickers:
        if tk in TV_IDX:
            df_tv = _tv_fetch(TV_IDX[tk])
            if not df_tv.empty and len(df_tv) >= 5:
                out[disp_name(tk)] = df_tv
            else:
                yf_list.append(tk)
                missing_idx.append(disp_name(tk))
        else:
            yf_list.append(tk)
    if yf_list:
        try:
            raw = yf.download(yf_list, period="5y", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
            for tk in yf_list:
                try:
                    df_s = raw[tk].dropna(how="all") if isinstance(raw.columns, pd.MultiIndex) else raw.dropna(how="all")
                    if not df_s.empty and len(df_s) >= 5:
                        out[disp_name(tk)] = df_s[["Open","High","Low","Close","Volume"]].copy()
                except Exception: continue
        except Exception: pass
    still_missing = [sec for sec in missing_idx if sec not in out and sec in SEC_STOCKS]
    if still_missing:
        b_syms = list({f"{s}.NS" for sec in still_missing for s in SEC_STOCKS[sec][:5]})
        try:
            b_raw = yf.download(b_syms, period="5y", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
            for sec in still_missing:
                dfs = []
                for s in SEC_STOCKS[sec][:5]:
                    t_s = f"{s}.NS"
                    if isinstance(b_raw.columns, pd.MultiIndex) and t_s in b_raw.columns.get_level_values(0):
                        d_tmp = b_raw[t_s][["Open","High","Low","Close","Volume"]].dropna()
                        if len(d_tmp) >= 5: dfs.append(d_tmp / d_tmp["Close"].iloc[0] * 1000.0)
                if dfs:
                    comb = sum(dfs) / len(dfs)
                    out[sec] = comb.dropna()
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
            c_d = df["Close"]
            c_w = df.groupby(idx.to_period("W-SUN"))["Close"].last()
            c_m = df.groupby(idx.year * 12 + idx.month)["Close"].last()
            c_q = df.groupby(idx.year * 4 + (idx.month - 1) // 3)["Close"].last()
            c_hy = df.groupby(idx.year * 2 + (idx.month - 1) // 6)["Close"].last()
            c_y = df.groupby(idx.year)["Close"].last()
            d_p, w_p, m_p, q_p, hy_p, y_p = _pct_series(c_d, 10), _pct_series(c_w, 6), _pct_series(c_m, 6), _pct_series(c_q, 6), _pct_series(c_hy, 6), _pct_series(c_y, 6)
            cmp = float(c_d.iloc[-1])
            hi52 = float(df["High"].iloc[-252:].max()) if len(df) >= 10 else cmp
            vol_avg = float(df["Volume"].iloc[-21:-1].mean()) if len(df) > 21 else float(df["Volume"].mean())
            vol_x = (float(df["Volume"].iloc[-1]) / vol_avg) if vol_avg > 0 else 1.0
            sec_tag = sym if sym in IDX_MAP else STK_SEC.get(sym, "NIFTY")
            row = {"Stock": sym, "Sector": sec_tag, "Price": cmp, "Vol(x)": vol_x, "52W High%": ((cmp - hi52) / hi52 * 100.0) if hi52 > 0 else 0.0}
            for i in range(11): row[f"D{i if i==0 else -i}%"] = d_p[i]
            for i in range(7):
                row[f"W{i if i==0 else -i}%"] = w_p[i]
                row[f"M{i if i==0 else -i}%"] = m_p[i]
                row[f"Q{i if i==0 else -i}%"] = q_p[i]
                row[f"HY{i if i==0 else -i}%"] = hy_p[i]
                row[f"Y{i if i==0 else -i}%"] = y_p[i]
            row[f"Last {cd}D%"] = ((c_d.iloc[-1] - c_d.iloc[-1 - cd]) / c_d.iloc[-1 - cd] * 100.0) if len(c_d) > cd else 0.0
            row[f"Last {cw}W%"] = ((c_w.iloc[-1] - c_w.iloc[-1 - cw]) / c_w.iloc[-1 - cw] * 100.0) if len(c_w) > cw else 0.0
            row[f"Last {cm}M%"] = ((c_m.iloc[-1] - c_m.iloc[-1 - cm]) / c_m.iloc[-1 - cm] * 100.0) if len(c_m) > cm else 0.0
            rows.append(row)
        except Exception: continue
    return pd.DataFrame(rows)
    
