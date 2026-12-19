import streamlit as st, pandas as pd, numpy as np, yfinance as yf, requests, re
from cloud_sync import *

REAL_IDX = {"NIFTY 50":"^NSEI","NIFTY BANK":"^NSEBANK","NIFTY IT":"^CNXIT","NIFTY AUTO":"^CNXAUTO","NIFTY PHARMA":"^CNXPHARMA","NIFTY FMCG":"^CNXFMCG","NIFTY METAL":"^CNXMETAL","NIFTY ENERGY":"^CNXENERGY","NIFTY REALTY":"^CNXREALTY","NIFTY INFRA":"^CNXINFRA","NIFTY MEDIA":"^CNXMEDIA","NIFTY PSU BANK":"^CNXPSUBANK","NIFTY FIN SERVICE":"^CNXFIN","NIFTY CONSUMPTION":"^CNXCONSUM","NIFTY COMMODITIES":"^CNXCMDT","NIFTY PSE":"^CNXPSE","NIFTY MNC":"^CNXMNC","NIFTY SERVICE":"^CNXSERVICE"}
SYN_IDX = {"NIFTY PVT BANK":25500.0,"NIFTY HEALTHCARE":14200.0,"NIFTY OIL & GAS":11400.0,"NIFTY CHEMICALS":12800.0,"NIFTY DEFENCE":6800.0,"NIFTY CPSE":6400.0,"NIFTY CONSUMER DURABLES":41500.0,"NIFTY CAPITAL MARKETS":4200.0}
GF_IDX = {"NIFTY PVT BANK":"NIFTYPVTBANK","NIFTY HEALTHCARE":"NIFTYHEALTHCARE","NIFTY OIL & GAS":"NIFTYOILGAS","NIFTY CHEMICALS":"NIFTYCHEMICALS","NIFTY DEFENCE":"NIFTYINDDEFENCE","NIFTY CPSE":"CPSE","NIFTY CONSUMER DURABLES":"NIFTYCONSRDURBL","NIFTY CAPITAL MARKETS":"NIFTYCAPITALMKT"}
ALL_IDX_NAMES = set(REAL_IDX.keys()) | set(SYN_IDX.keys())
REV_IDX = {v: k for k, v in REAL_IDX.items()}

SEC_DATA = {
    "NIFTY BANK": {"HDFCBANK":28.50,"ICICIBANK":23.40,"SBIN":10.20,"KOTAKBANK":9.60,"AXISBANK":9.40,"INDUSINDBK":5.10,"BANKBARODA":3.20,"PNB":2.80,"CANBK":2.40,"FEDERALBNK":2.10,"IDFCFIRSTB":1.80,"AUBANK":1.50},
    "NIFTY IT": {"INFY":27.50,"TCS":24.80,"HCLTECH":11.60,"TECHM":9.80,"WIPRO":7.60,"LTIM":5.40,"PERSISTENT":5.10,"COFORGE":4.30,"MPHASIS":2.20,"OFSS":1.70,"KPITTECH":1.50},
    "NIFTY AUTO": {"M&M":21.50,"MARUTI":18.40,"TATAMOTORS":14.20,"BAJAJ-AUTO":10.80,"EICHERMOT":8.20,"TVSMOTOR":6.50,"HEROMOTOCO":5.40,"BHARATFORG":3.80,"ASHOKLEY":3.60,"MOTHERSON":3.20,"BALKRISIND":2.40,"MRF":2.00},
    "NIFTY PHARMA": {"SUNPHARMA":24.60,"CIPLA":11.80,"DRREDDY":10.50,"DIVISLAB":10.20,"LUPIN":7.40,"TORNTPHARM":6.80,"AUROPHARMA":6.40,"ZYDUSLIFE":6.10,"ALKEM":5.20,"BIOCON":4.20,"GLENMARK":3.60,"IPCALAB":3.20},
    "NIFTY FMCG": {"ITC":24.80,"HINDUNILVR":22.40,"NESTLEIND":8.90,"TATACONSUM":7.80,"BRITANNIA":7.20,"VBL":6.80,"GODREJCP":5.60,"MARICO":4.80,"DABUR":4.40,"COLPAL":3.80,"UNITDSPR":2.10,"UBL":1.40},
    "NIFTY METAL": {"TATASTEEL":21.40,"JSWSTEEL":19.80,"HINDALCO":16.50,"VEDL":12.80,"ADANIENT":9.40,"JINDALSTEL":6.80,"NMDC":4.20,"SAIL":3.40,"NATIONALUM":2.60,"HINDZINC":1.80,"APLAPOLLO":1.30},
    "NIFTY ENERGY": {"RELIANCE":34.00,"NTPC":14.80,"POWERGRID":13.20,"ONGC":11.40,"TATAPOWER":6.40,"BPCL":5.80,"IOC":5.20,"GAIL":4.40,"ADANIPOWER":2.10,"ADANIGREEN":1.40,"JSWENERGY":0.80,"NHPC":0.50},
    "NIFTY REALTY": {"DLF":26.40,"LODHA":18.50,"GODREJPROP":16.80,"OBEROIRLTY":12.40,"PRESTIGE":10.80,"PHOENIXLTD":8.60,"BRIGADE":3.80,"SOBHA":2.70},
    "NIFTY INFRA": {"LT":31.50,"BHARTIARTL":16.20,"ULTRACEMCO":9.80,"GRASIM":7.40,"ADANIPORTS":6.80,"INDIGO":6.40,"SIEMENS":5.80,"ABB":4.60,"AMBUJACEM":4.20,"CUMMINSIND":3.40,"BHEL":2.20,"SHREECEM":1.70},
    "NIFTY MEDIA": {"SUNTV":28.40,"ZEEL":22.60,"PVRINOX":19.80,"NAZARA":11.20,"NETWORK18":7.40,"SAREGAMA":6.40,"TV18BRDCST":4.20},
    "NIFTY DEFENCE": {"HAL":28.50,"BEL":26.40,"MAZDOCK":12.80,"SOLARINDS":11.40,"COCHINSHIP":6.80,"BDL":5.60,"DATAPATTNS":3.80,"GRSE":2.90,"PARAS":1.80},
    "NIFTY FIN SERVICE": {"BAJFINANCE":24.80,"BAJAJFINSV":11.60,"SHRIRAMFIN":8.40,"CHOLAFIN":7.80,"JIOFIN":7.60,"SBILIFE":7.20,"HDFCLIFE":6.80,"PFC":6.40,"RECLTD":6.20,"MUTHOOTFIN":4.60,"ICICIGI":3.40,"ICICIPRULI":2.80,"SBICARD":2.40},
    "NIFTY HEALTHCARE": {"APOLLOHOSP":26.80,"MAXHEALTH":24.20,"FORTIS":16.40,"SYNGENE":9.80,"LALPATHLAB":8.40,"ASTERDM":6.20,"NH":4.60,"METROPOLIS":3.60},
    "NIFTY CHEMICALS": {"PIDILITIND":22.40,"SRF":18.60,"PIIND":15.80,"UPL":11.40,"DEEPAKNTR":8.20,"NAVINFLUOR":6.80,"FLUOROCHEM":6.40,"TATACHEM":4.60,"AARTIIND":3.20,"ATUL":2.60},
    "NIFTY CONSUMER DURABLES": {"TITAN":29.40,"HAVELLS":16.80,"DIXON":15.40,"VOLTAS":11.20,"BLUESTARCO":8.60,"CROMPTON":6.40,"KAJARIACER":4.20,"BATAINDIA":3.60,"WHIRLPOOL":2.40,"CENTURYPLY":2.00},
    "NIFTY CAPITAL MARKETS": {"BSE":24.60,"CDSL":18.80,"MCX":14.40,"HDFCAMC":13.60,"ANGELONE":8.40,"CAMS":6.80,"MOTILALOFS":5.20,"360ONE":3.80,"KFINTECH":2.40,"NAM-INDIA":2.00},
    "NIFTY CONSUMPTION": {"ASIANPAINT":22.40,"TRENT":20.80,"ZOMATO":16.20,"DMART":14.40,"NAUKRI":10.20,"INDHOTEL":8.40,"PAGEIND":4.20,"JUBLFOOD":3.40},
    "NIFTY OIL & GAS": {"HINDPETRO":24.50,"PETRONET":21.20,"IGL":16.80,"OIL":14.40,"MGL":10.20,"GUJGASLTD":7.50,"ATGL":5.40},
    "NIFTY PSU BANK": {"UNIONBANK":32.40,"INDIANB":24.80,"BANKINDIA":16.20,"MAHABANK":11.40,"CENTRALBK":8.40,"UCOBANK":6.80},
    "NIFTY PVT BANK": {"BANDHANBNK":55.00,"RBLBANK":45.00},
    "NIFTY COMMODITIES": {"ACC":34.00,"DALBHARAT":33.50,"JKCEMENT":32.50},
    "NIFTY CPSE": {"COALINDIA":42.50,"IRCTC":24.00,"SJVN":14.50,"NBCC":10.50,"NLCINDIA":8.50},
    "NIFTY PSE": {"IRFC":38.00,"RVNL":34.00,"IRCON":28.00},
    "NIFTY MNC": {"BOSCHLTD":45.00,"HONAUT":30.00,"3MINDIA":25.00},
    "NIFTY SERVICE": {"CONCOR":50.00,"DELHIVERY":50.00},
}
SEC_STOCKS = {sec: list(stks.keys()) for sec, stks in SEC_DATA.items()}
STK_SEC = {st_nm: sec_nm for sec_nm, stks in SEC_DATA.items() for st_nm in stks}
STK_WT = {st_nm: wt for stks in SEC_DATA.values() for st_nm, wt in stks.items()}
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
                    for x in items:
                        live_wt[(sec, x["symbol"].upper())] = round(float(x["ffmc"]) / tot_ffmc * 100.0, 2)
    except Exception:
        pass
    return live_wt

def clean_syms(txt):
    return list(dict.fromkeys([s.strip().upper() for s in str(txt).replace("\n", ",").split(",") if s.strip()]))

def to_yf_ticker(sym):
    s = str(sym).strip().upper()
    if s in REAL_IDX: return REAL_IDX[s]
    if s in SYN_IDX: return f"__SYN__{s}"
    return s if s.endswith(".NS") or s.startswith("^") else f"{s}.NS"

def disp_name(tk):
    if str(tk).startswith("__SYN__"): return tk.replace("__SYN__", "")
    return REV_IDX.get(tk, tk.replace(".NS", ""))

def _nse_live_indices():
    out = {}
    try:
        s = requests.Session()
        h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "application/json"}
        s.get("https://nseindia.com", headers=h, timeout=4)
        r = s.get("https://nseindia.com", headers=h, timeout=5).json()
        out = {item["index"].upper(): float(item["last"]) for item in r.get("data", []) if "index" in item and "last" in item}
    except Exception:
        pass
    for sec, gf_sym in GF_IDX.items():
        if sec not in out:
            try:
                html = requests.get(f"https://google.com{gf_sym}:INDEXNSE", headers={"User-Agent": "Mozilla/5.0"}, timeout=4).text
                m = re.search(r'data-last-price="([\d.]+)"', html)
                if m: out[sec] = float(m.group(1))
            except Exception:
                continue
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
    for tk, df_s in {**_dl_batch(idx_tks), **_dl_batch(stk_tks)}.items():
        out[disp_name(tk)] = df_s
    need_syn = list(dict.fromkeys(syn_secs + [disp_name(tk) for tk in idx_tks if disp_name(tk) not in out and disp_name(tk) in SEC_STOCKS]))
    if need_syn:
        nse_px = _nse_live_indices()
        b_syms = list({f"{s}.NS" for sec in need_syn for s in SEC_STOCKS.get(sec, [])[:6]})
        b_data = _dl_batch(b_syms)
        for sec in need_syn:
            dfs = []
            for s in SEC_STOCKS.get(sec, [])[:6]:
                d_tmp = b_data.get(f"{s}.NS")
                if d_tmp is not None and len(d_tmp) >= 5: dfs.append(d_tmp / d_tmp["Close"].iloc[-1])
            if dfs:
                comb = (sum(dfs) / len(dfs)).dropna()
                anchor = nse_px.get(sec, SYN_IDX.get(sec, 10000.0))
                for col in ["Open","High","Low","Close"]: comb[col] = comb[col] * anchor
                out[sec] = comb
    return out

def _pct_series(s, n):
    vals = []
    for i in range(n + 1):
        idx_c = -1 - i
        vals.append(((s.iloc[idx_c] - s.iloc[idx_c - 1]) / s.iloc[idx_c - 1] * 100.0) if (len(s) > i + 1 and s.iloc[idx_c - 1] != 0) else 0.0)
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
            row = {"Stock": sym, "Sector": sym if sym in ALL_IDX_NAMES else STK_SEC.get(sym, "NIFTY"), "Price": cmp, "Vol(x)": vol_x, "52W High%": ((cmp - hi52) / hi52 * 100.0) if hi52 > 0 else 0.0}
            for i in range(11): row[f"D{i if i==0 else -i}%"] = d_p[i]
            for i in range(7):
                row[f"W{i if i==0 else -i}%"], row[f"M{i if i==0 else -i}%"], row[f"Q{i if i==0 else -i}%"], row[f"HY{i if i==0 else -i}%"], row[f"Y{i if i==0 else -i}%"] = w_p[i], m_p[i], q_p[i], hy_p[i], y_p[i]
            row[f"Last {cd}D%"] = ((c_d.iloc[-1] - c_d.iloc[-1 - cd]) / c_d.iloc[-1 - cd] * 100.0) if len(c_d) > cd else 0.0
            row[f"Last {cw}W%"] = ((c_w.iloc[-1] - c_w.iloc[-1 - cw]) / c_w.iloc[-1 - cw] * 100.0) if len(c_w) > cw else 0.0
            row[f"Last {cm}M%"] = ((c_m.iloc[-1] - c_m.iloc[-1 - cm]) / c_m.iloc[-1 - cm] * 100.0) if len(c_m) > cm else 0.0
            rows.append(row)
        except Exception: continue
    return pd.DataFrame(rows)
    
