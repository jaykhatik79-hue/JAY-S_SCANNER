import streamlit as st, yfinance as yf, pandas as pd
import requests, io, os, re, json, base64, time
from sector_map import SEC_IDX, get_sym_sector

REPO, CFG_FILE = "jaykhatik79-hue/JAY-S_SCANNER", "user_profiles.json"
GH_API = "".join(map(chr, [104,116,116,112,115,58,47,47,97,112,105,46,103,105,116,104,117,98,46,99,111,109,47,114,101,112,111,115,47])) + f"{REPO}/contents/{CFG_FILE}"
ALL_DS_COLS = ["Stock","Chart","Zone","TF","All Nearest Zones","Status","Score","CMP","Proximal","Distal","Dist %","Risk %","Leg Move %","Leg Pts","Pattern","Origin","Leg-Out","Vol(x)"]
WL_NAMES = [f"Watchlist {i}" for i in range(1, 11)]

def clean_syms(txt):
    out, seen = [], set()
    for t in re.split(r'[,\n\r\t]+', txt):
        s = t.strip().upper().replace("NSE:", "").replace("BSE:", "").replace("-EQ", "").replace(".NS", "").strip()
        if s and s not in seen: seen.add(s); out.append(s)
    return out

@st.cache_data(ttl=86400)
def get_n500():
    if os.path.exists("ind_nifty500list.csv"):
        df = pd.read_csv("ind_nifty500list.csv")[["Symbol", "Industry"]]
        df["Ticker"] = df["Symbol"].str.strip() + ".NS"; return df
    u1 = "".join(map(chr, [104,116,116,112,115,58,47,47,114,97,119,46,103,105,116,104,117,98,117,115,101,114,99,111,110,116,101,110,116,46,99,111,109,47,107,112,114,111,104,105,116,104,47,110,115,101,45,115,116,111,99,107,45,100,97,116,97,47,109,97,115,116,101,114,47,105,110,100,95,110,105,102,116,121,53,48,48,108,105,115,116,46,99,115,118]))
    try:
        r = requests.get(u1, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        if r.status_code == 200 and "Symbol" in r.text:
            df = pd.read_csv(io.StringIO(r.text))[["Symbol", "Industry"]]
            df["Ticker"] = df["Symbol"].str.strip() + ".NS"; return df
    except Exception: pass
    df = pd.DataFrame([("RELIANCE","Oil & Gas"),("TCS","IT"),("HDFCBANK","Bank"),("INFY","IT"),("SBIN","PSU Bank"),("TRENT","Retail"),("BEL","Defence"),("HAL","Defence")], columns=["Symbol","Industry"])
    df["Ticker"] = df["Symbol"] + ".NS"; return df

def default_tf_cfgs():
    return {"1Y":{"legin":20.0,"b_rng":15.0,"b_body":60,"legout":45.0,"max_z":1},"6M":{"legin":15.0,"b_rng":12.0,"b_body":60,"legout":30.0,"max_z":1},"3M":{"legin":10.0,"b_rng":9.0,"b_body":60,"legout":20.0,"max_z":2},"1M":{"legin":7.0,"b_rng":6.0,"b_body":60,"legout":14.0,"max_z":2},"1W":{"legin":4.0,"b_rng":4.0,"b_body":60,"legout":8.0,"max_z":2},"1D":{"legin":2.0,"b_rng":2.5,"b_body":60,"legout":4.0,"max_z":3}}

def default_wb(): return {"D":1.0,"W":2.0,"M":5.0,"Q":10.0,"HY":15.0,"Y":20.0}
def default_cc(): return {"use":False,"stock":"#1e3a5f","chart":"#0f4c5c","price":"#2b2d42"}
def make_wl_entry(name="", s=""): return {"name":name,"stocks":s,"g":{"max_b":3,"min_vol":1.0,"fresh":"100% Untested","ema":"Off","near":3.5,"gap":False},"tfs":default_tf_cfgs(),"wb":default_wb(),"cc":default_cc()}

def default_profiles():
    seeds = {"Jay":"RELIANCE, TCS, HDFCBANK, SBIN, INFY, TRENT, BEL, HAL","Friend 1":"ICICIBANK, AXISBANK, KOTAKBANK, BAJFINANCE, MARUTI","Friend 2":"SUNPHARMA, CIPLA, DRREDDY, LUPIN, DIVISLAB","Friend 3":"NTPC, POWERGRID, COALINDIA, ONGC, TATASTEEL","Friend 4":"LT, SIEMENS, ABB, CUMMINSIND, BHEL","Friend 5":"BHARTIARTL, TITAN, ASIANPAINT, ULTRACEMCO, NESTLEIND"}
    return {u: {"wls": {w: make_wl_entry(w, s if w == "Watchlist 1" else "") for w in WL_NAMES}} for u, s in seeds.items()}

def _merge_with_base(data):
    base = default_profiles()
    if data:
        for u, uval in data.items():
            if u not in base: base[u] = {"wls": {w: make_wl_entry(w) for w in WL_NAMES}}
            if "wls" in uval:
                for w, wval in uval["wls"].items():
                    if w not in base[u]["wls"]: base[u]["wls"][w] = make_wl_entry(w)
                    base[u]["wls"][w].update(wval)
                    if not base[u]["wls"][w].get("name"): base[u]["wls"][w]["name"] = w
            elif "stocks" in uval: base[u]["wls"]["Watchlist 1"].update(uval)
    return base

def load_cloud_profiles():
    data = None
    try:
        tok = st.secrets.get("GITHUB_TOKEN", "")
        hdr = {"Authorization": f"token {tok}", "Accept": "application/vnd.github.v3+json"} if tok else {"Accept": "application/vnd.github.v3+json"}
        r = requests.get(GH_API, headers=hdr, timeout=8)
        if r.status_code == 200: data = json.loads(base64.b64decode(r.json()["content"]).decode("utf-8"))
    except Exception: pass
    if not data and os.path.exists(CFG_FILE):
        try:
            with open(CFG_FILE, "r", encoding="utf-8") as f: data = json.load(f)
        except Exception: pass
    return _merge_with_base(data)

def push_profiles_to_github(profiles_dict, msg="Update profiles"):
    try:
        with open(CFG_FILE, "w", encoding="utf-8") as f: json.dump(profiles_dict, f, indent=2)
    except Exception: pass
    tok = st.secrets.get("GITHUB_TOKEN", "")
    if not tok: return False, "GITHUB_TOKEN missing"
    try:
        hdr = {"Authorization": f"token {tok}", "Accept": "application/vnd.github.v3+json"}
        rg = requests.get(GH_API, headers=hdr, timeout=8)
        sha = rg.json().get("sha") if rg.status_code == 200 else None
        pl = {"message": msg, "content": base64.b64encode(json.dumps(profiles_dict, indent=2).encode("utf-8")).decode("utf-8")}
        if sha: pl["sha"] = sha
        rp = requests.put(GH_API, headers=hdr, json=pl, timeout=10)
        return (True, "Saved permanently to GitHub!") if rp.status_code in (200, 201) else (False, f"Error: {rp.status_code}")
    except Exception as e: return False, str(e)

def save_user_state(uch, wch, custom_name, cwl, hide_c_cols, u_data):
    stfs, sg, sv, swb, scc, k_id = u_data.get("tfs", default_tf_cfgs()), u_data.get("g", {}), u_data.get("v", {}), u_data.get("wb", default_wb()), u_data.get("cc", default_cc()), f"{uch}_{wch}"
    ftfs = {tk: {"legin":st.session_state.get(f"li_{k_id}_{tk}",stfs[tk]["legin"]),"b_rng":st.session_state.get(f"br_{k_id}_{tk}",stfs[tk]["b_rng"]),"b_body":st.session_state.get(f"bb_{k_id}_{tk}",stfs[tk]["b_body"]),"legout":st.session_state.get(f"lo_{k_id}_{tk}",stfs[tk]["legout"]),"max_z":1} for tk in ["1Y","6M","3M","1M","1W","1D"]}
    fg = {k: st.session_state.get(f"{p}_{k_id}", sg.get(k, dv)) for k, p, dv in [("max_b","mb",3),("min_vol","mv",1.0),("fresh","fr","100% Untested"),("ema","em","Off"),("near","nr",3.5),("gap","gp",False)]}
    fv = {k: st.session_state.get(f"{k}_{k_id}", sv.get(k, dv)) for k, dv in [("tfv","All Timeframes"),("zf","All"),("cf","All"),("sf","All")]}
    fwb = {k: st.session_state.get(f"wb_{k}_{k_id}", swb.get(k, dv)) for k, dv in default_wb().items()}
    fcc = {k: st.session_state.get(f"cc_{k}_{k_id}", scc.get(k, dv)) for k, dv in default_cc().items()}
    fcols = list(st.session_state.get(f"dc_{k_id}", u_data.get("ds_cols", ALL_DS_COLS))) or ["Stock"]
    st.session_state["profiles"][uch]["wls"][wch] = {"name": custom_name.strip() or wch, "stocks": ", ".join(cwl), "tfs": ftfs, "g": fg, "v": fv, "wb": fwb, "cc": fcc, "ds_cols": fcols, "h_cols": list(hide_c_cols)}
    return push_profiles_to_github(st.session_state["profiles"], f"Update {uch} {wch}")

@st.cache_data(ttl=1800, show_spinner=False)
def get_hist(tickers):
    t_list, dmap = list(tickers), {}
    for i in range(0, len(t_list), 100):
        b, raw = t_list[i:i + 100], None
        for _ in range(3):
            try:
                raw = yf.download(b, period="max", interval="1d", group_by="ticker", progress=False, threads=True)
                if raw is not None and not raw.empty: break
            except Exception: time.sleep(1.5)
        if raw is None or raw.empty: continue
        for t in b:
            try:
                df = (raw.copy() if len(b) == 1 else raw[t].copy()).dropna(subset=["Close", "Open", "High", "Low"])
                if len(df) >= 30: dmap[t.replace(".NS", "")] = df
            except Exception: continue
    return dmap

def _res_7(c, rule):
    p = c.resample(rule).last().dropna().pct_change() * 100
    return [round(float(p.iloc[-1 - k]), 2) if len(p) > k and pd.notna(p.iloc[-1 - k]) else 0.0 for k in range(7)]

def candle_df(dmap, cd, cw, cm):
    rows, n5 = [], get_n500().set_index("Symbol")["Industry"].to_dict()
    tv = "".join(map(chr, [104,116,116,112,115,58,47,47,119,119,119,46,116,114,97,100,105,110,103,118,105,101,119,46,99,111,109,47,99,104,97,114,116,47,63,115,121,109,98,111,108,61,78,83,69,37,51,65]))
    for sym, df in dmap.items():
        try:
            c = df["Close"]
            cmp, prev, va, h1y = round(float(c.iloc[-1]), 2), float(c.iloc[-2]), float(df["Volume"].iloc[-21:-1].mean()), float(df["High"].iloc[-252:].max())
            dp, sec_nm = c.pct_change() * 100, get_sym_sector(sym, n5.get(sym, ""))
            wv, mv, qv, hv, yv = _res_7(c, "W-FRI"), _res_7(c, "ME"), _res_7(c, "QE"), _res_7(c, "6ME"), _res_7(c, "YE")
            row = {"Stock": sym, "Chart": f"{tv}{sym}", "Sector": sec_nm, "Sec Chart": f"{tv}{SEC_IDX.get(sec_nm, 'NIFTY')}", "Price": cmp, "Today %": round((cmp - prev) / prev * 100, 2), "Vol(x)": round(float(df["Volume"].iloc[-1]) / va, 2) if va > 0 else 0.0, "52W High%": round((cmp - h1y) / h1y * 100, 2), f"Last {cd}D%": round((cmp - float(c.iloc[-1 - min(len(c) - 1, cd)])) / float(c.iloc[-1 - min(len(c) - 1, cd)]) * 100, 2), f"Last {cw}W%": round((cmp - float(c.iloc[-1 - min(len(c) - 1, cw * 5)])) / float(c.iloc[-1 - min(len(c) - 1, cw * 5)]) * 100, 2), f"Last {cm}M%": round((cmp - float(c.iloc[-1 - min(len(c) - 1, cm * 21)])) / float(c.iloc[-1 - min(len(c) - 1, cm * 21)]) * 100, 2)}
            for k in range(11): row[f"D{'0' if k == 0 else f'-{k}'}%"] = round(float(dp.iloc[-1 - k]), 2) if len(dp) > k and pd.notna(dp.iloc[-1 - k]) else 0.0
            for k in range(7):
                s = "0" if k == 0 else f"-{k}"
                row[f"W{s}%"], row[f"M{s}%"], row[f"Q{s}%"], row[f"HY{s}%"], row[f"Y{s}%"] = wv[k], mv[k], qv[k], hv[k], yv[k]
            rows.append(row)
        except Exception: continue
            
