import streamlit as st, yfinance as yf

SEC_IDX = {
    "NIFTY BANK": "BANKNIFTY", "NIFTY PSU BANK": "CNXPSUBANK", "NIFTY FIN SERVICE": "CNXFINANCE",
    "NIFTY IT": "CNXIT", "NIFTY AUTO": "CNXAUTO", "NIFTY PHARMA": "CNXPHARMA",
    "NIFTY HEALTHCARE": "CNXHEALTHCARE", "NIFTY FMCG": "CNXFMCG", "NIFTY METAL": "CNXMETAL",
    "NIFTY ENERGY": "CNXENERGY", "NIFTY OIL & GAS": "CNXOILGAS", "NIFTY REALTY": "CNXREALTY",
    "NIFTY INFRA": "CNXINFRA", "NIFTY MEDIA": "CNXMEDIA", "NIFTY CONSR DURBL": "CNXCONSUM",
    "NIFTY DEFENCE": "NIFTYINDDEFENCE", "NIFTY COMMODITIES": "CNXCOMMODITIES", "NSE INDEX": "NIFTY"
}

IDX_YF = {
    "NIFTY": "^NSEI", "NIFTY50": "^NSEI", "NIFTY 50": "^NSEI",
    "BANKNIFTY": "^NSEBANK", "NIFTYBANK": "^NSEBANK", "NIFTY BANK": "^NSEBANK",
    "FINNIFTY": "NIFTY_FIN_SERVICE.NS", "NIFTYFINSERVICE": "NIFTY_FIN_SERVICE.NS",
    "CNXIT": "^CNXIT", "NIFTYIT": "^CNXIT", "NIFTY IT": "^CNXIT",
    "CNXAUTO": "^CNXAUTO", "NIFTYAUTO": "^CNXAUTO", "NIFTY AUTO": "^CNXAUTO",
    "CNXPHARMA": "^CNXPHARMA", "NIFTYPHARMA": "^CNXPHARMA", "NIFTY PHARMA": "^CNXPHARMA",
    "CNXFMCG": "^CNXFMCG", "NIFTYFMCG": "^CNXFMCG", "NIFTY FMCG": "^CNXFMCG",
    "CNXMETAL": "^CNXMETAL", "NIFTYMETAL": "^CNXMETAL", "NIFTY METAL": "^CNXMETAL",
    "CNXENERGY": "^CNXENERGY", "NIFTYENERGY": "^CNXENERGY", "NIFTY ENERGY": "^CNXENERGY",
    "CNXREALTY": "^CNXREALTY", "NIFTYREALTY": "^CNXREALTY", "NIFTY REALTY": "^CNXREALTY",
    "CNXINFRA": "^CNXINFRA", "NIFTYINFRA": "^CNXINFRA", "NIFTY INFRA": "^CNXINFRA",
    "CNXMEDIA": "^CNXMEDIA", "NIFTYMEDIA": "^CNXMEDIA", "NIFTY MEDIA": "^CNXMEDIA",
    "CNXPSUBANK": "^CNXPSUBANK", "NIFTYPSUBANK": "^CNXPSUBANK",
    "MIDCAP": "^NSEMDCP50", "NIFTYMIDCAP": "^NSEMDCP50", "SENSEX": "^BSESN", "INDIAVIX": "^INDIAVIX"
}

def to_yf_ticker(sym):
    s = sym.strip().upper()
    return IDX_YF.get(s, IDX_YF.get(s.replace(" ", ""), f"{s}.NS"))

def from_yf_ticker(yf_tk):
    rev = {v: k for k, v in IDX_YF.items() if " " not in k and not k.endswith("50")}
    return rev.get(yf_tk, yf_tk.replace(".NS", ""))

def map_real_sector(sym, raw=""):
    s, ind = sym.upper(), str(raw).lower()
    if s in IDX_YF or s.replace(" ", "") in IDX_YF: return "NSE INDEX"
    if s in {"SBIN","BANKBARODA","PNB","CANBK","UNIONBANK","INDIANB","MAHABANK","IOB","UCOBANK","CENTRALBK"}: return "NIFTY PSU BANK"
    if s in {"HDFCBANK","ICICIBANK","AXISBANK","KOTAKBANK","INDUSINDBK","FEDERALBNK","IDFCFIRSTB","AUBANK","BANDHANBNK","RBLBANK"}: return "NIFTY BANK"
    if s in {"BEL","HAL","MAZDOCK","BDL","COCHINSHIP","GRSE","DATAPATTNS","PARAS","ASTRAMICRO","SOLARINDS"}: return "NIFTY DEFENCE"
    if "bank" in ind: return "NIFTY BANK"
    if any(k in ind for k in ["financ","nbfc","insur","brok","amc","invest"]): return "NIFTY FIN SERVICE"
    if any(k in ind for k in ["it ","software","tech","computer"]): return "NIFTY IT"
    if any(k in ind for k in ["auto","tyre","vehicle","motor"]): return "NIFTY AUTO"
    if any(k in ind for k in ["pharma","drug","biotech"]): return "NIFTY PHARMA"
    if any(k in ind for k in ["health","hospital","diagnostic"]): return "NIFTY HEALTHCARE"
    if any(k in ind for k in ["fmcg","food","beverage","tobacco","personal","household"]): return "NIFTY FMCG"
    if any(k in ind for k in ["metal","steel","alumin","copper","zinc","mining"]): return "NIFTY METAL"
    if any(k in ind for k in ["oil","gas","petro","refin"]): return "NIFTY OIL & GAS"
    if any(k in ind for k in ["power","energy","electric","utilit"]): return "NIFTY ENERGY"
    if any(k in ind for k in ["realty","real estate","housing"]): return "NIFTY REALTY"
    if any(k in ind for k in ["infra","construct","cement","capital goods","engineer","rail"]): return "NIFTY INFRA"
    if any(k in ind for k in ["media","entertain","broadcast"]): return "NIFTY MEDIA"
    if any(k in ind for k in ["consumer","retail","textile","apparel","jewel","durable"]): return "NIFTY CONSR DURBL"
    return "NIFTY COMMODITIES"

@st.cache_data(ttl=604800)
def get_sym_sector(sym, ind_hint=""):
    if sym.upper() in IDX_YF or sym.upper().replace(" ", "") in IDX_YF: return "NSE INDEX"
    if ind_hint: return map_real_sector(sym, ind_hint)
    try:
        info = yf.Ticker(f"{sym}.NS").info
        return map_real_sector(sym, f"{info.get('sector','')} {info.get('industry','')}")
    except Exception: return "NIFTY COMMODITIES"
        
