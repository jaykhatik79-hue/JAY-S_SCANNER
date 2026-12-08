import streamlit as st, yfinance as yf

SEC_IDX = {
    "NIFTY BANK": "BANKNIFTY", "NIFTY PVT BANK": "NIFTYPVTBANK", "NIFTY PSU BANK": "CNXPSUBANK",
    "NIFTY FIN SERVICE": "CNXFINANCE", "NIFTY IT": "CNXIT", "NIFTY AUTO": "CNXAUTO",
    "NIFTY PHARMA": "CNXPHARMA", "NIFTY HEALTHCARE": "CNXHEALTHCARE", "NIFTY FMCG": "CNXFMCG",
    "NIFTY METAL": "CNXMETAL", "NIFTY ENERGY": "CNXENERGY", "NIFTY OIL & GAS": "CNXOILGAS",
    "NIFTY REALTY": "CNXREALTY", "NIFTY INFRA": "CNXINFRA", "NIFTY MEDIA": "CNXMEDIA",
    "NIFTY CONSR DURBL": "CNXCONSUM", "NIFTY DEFENCE": "NIFTYINDDEFENCE",
    "NIFTY COMMODITIES": "CNXCOMMODITIES", "NIFTY PSE": "CNXPSE", "NSE INDEX": "NIFTY"
}

IDX_YF = {
    "NIFTY": "^NSEI", "NIFTY50": "^NSEI", "BANKNIFTY": "^NSEBANK", "NIFTYBANK": "^NSEBANK",
    "FINNIFTY": "NIFTY_FIN_SERVICE.NS", "CNXIT": "^CNXIT", "NIFTYIT": "^CNXIT",
    "CNXAUTO": "^CNXAUTO", "NIFTYAUTO": "^CNXAUTO", "CNXPHARMA": "^CNXPHARMA", "NIFTYPHARMA": "^CNXPHARMA",
    "CNXFMCG": "^CNXFMCG", "NIFTYFMCG": "^CNXFMCG", "CNXMETAL": "^CNXMETAL", "NIFTYMETAL": "^CNXMETAL",
    "CNXENERGY": "^CNXENERGY", "NIFTYENERGY": "^CNXENERGY", "CNXREALTY": "^CNXREALTY", "NIFTYREALTY": "^CNXREALTY",
    "CNXINFRA": "^CNXINFRA", "NIFTYINFRA": "^CNXINFRA", "CNXMEDIA": "^CNXMEDIA", "NIFTYMEDIA": "^CNXMEDIA",
    "CNXPSUBANK": "^CNXPSUBANK", "NIFTYPSUBANK": "^CNXPSUBANK", "CNXPSE": "^CNXPSE",
    "CNXCOMMODITIES": "^CNXCMDT", "NIFTYCOMMODITIES": "^CNXCMDT",
    "MIDCAP": "^NSEMDCP50", "NIFTYMIDCAP": "^NSEMDCP50", "SENSEX": "^BSESN", "INDIAVIX": "^INDIAVIX"
}

EXACT_SEC = {
    "INFY":"NIFTY IT","TCS":"NIFTY IT","WIPRO":"NIFTY IT","HCLTECH":"NIFTY IT","TECHM":"NIFTY IT","LTIM":"NIFTY IT","LTTS":"NIFTY IT","PERSISTENT":"NIFTY IT","COFORGE":"NIFTY IT","MPHASIS":"NIFTY IT","KPITTECH":"NIFTY IT","TATAELXSI":"NIFTY IT","OFSS":"NIFTY IT","CYIENT":"NIFTY IT","BSOFT":"NIFTY IT","ZENSARTECH":"NIFTY IT","SONATSOFTW":"NIFTY IT","INTELLECT":"NIFTY IT",
    "SBIN":"NIFTY PSU BANK","BANKBARODA":"NIFTY PSU BANK","PNB":"NIFTY PSU BANK","CANBK":"NIFTY PSU BANK","UNIONBANK":"NIFTY PSU BANK","INDIANB":"NIFTY PSU BANK","MAHABANK":"NIFTY PSU BANK","IOB":"NIFTY PSU BANK","UCOBANK":"NIFTY PSU BANK","CENTRALBK":"NIFTY PSU BANK",
    "HDFCBANK":"NIFTY PVT BANK","ICICIBANK":"NIFTY PVT BANK","AXISBANK":"NIFTY PVT BANK","KOTAKBANK":"NIFTY PVT BANK","INDUSINDBK":"NIFTY PVT BANK","FEDERALBNK":"NIFTY PVT BANK","IDFCFIRSTB":"NIFTY PVT BANK","AUBANK":"NIFTY PVT BANK","BANDHANBNK":"NIFTY PVT BANK","RBLBANK":"NIFTY PVT BANK",
    "BEL":"NIFTY DEFENCE","HAL":"NIFTY DEFENCE","MAZDOCK":"NIFTY DEFENCE","BDL":"NIFTY DEFENCE","COCHINSHIP":"NIFTY DEFENCE","GRSE":"NIFTY DEFENCE","DATAPATTNS":"NIFTY DEFENCE","PARAS":"NIFTY DEFENCE","ASTRAMICRO":"NIFTY DEFENCE","SOLARINDS":"NIFTY DEFENCE","ZENTEC":"NIFTY DEFENCE","BEML":"NIFTY DEFENCE",
    "APOLLOHOSP":"NIFTY HEALTHCARE","MAXHEALTH":"NIFTY HEALTHCARE","FORTIS":"NIFTY HEALTHCARE","MEDANTA":"NIFTY HEALTHCARE","LALPATHLAB":"NIFTY HEALTHCARE","METROPOLIS":"NIFTY HEALTHCARE","NH":"NIFTY HEALTHCARE","ASTERDM":"NIFTY HEALTHCARE",
    "RELIANCE":"NIFTY OIL & GAS","ONGC":"NIFTY OIL & GAS","IOC":"NIFTY OIL & GAS","BPCL":"NIFTY OIL & GAS","HINDPETRO":"NIFTY OIL & GAS","GAIL":"NIFTY OIL & GAS","PETRONET":"NIFTY OIL & GAS","IGL":"NIFTY OIL & GAS","MGL":"NIFTY OIL & GAS","GUJGASLTD":"NIFTY OIL & GAS","OIL":"NIFTY OIL & GAS",
    "ULTRACEMCO":"NIFTY COMMODITIES","AMBUJACEM":"NIFTY COMMODITIES","SHREECEM":"NIFTY COMMODITIES","ACC":"NIFTY COMMODITIES","GRASIM":"NIFTY COMMODITIES","SRF":"NIFTY COMMODITIES","PIIND":"NIFTY COMMODITIES","DEEPAKNTR":"NIFTY COMMODITIES","UPL":"NIFTY COMMODITIES","NAVINFLUOR":"NIFTY COMMODITIES","ATUL":"NIFTY COMMODITIES","COROMANDEL":"NIFTY COMMODITIES",
    "BHARTIARTL":"NIFTY INFRA","INDUSTOWER":"NIFTY INFRA","IDEA":"NIFTY INFRA","TATACOMM":"NIFTY INFRA","ADANIPORTS":"NIFTY INFRA","CONCOR":"NIFTY INFRA","IRCTC":"NIFTY INFRA","RVNL":"NIFTY INFRA","IRFC":"NIFTY PSE",
    "TITAN":"NIFTY CONSR DURBL","TRENT":"NIFTY CONSR DURBL","ASIANPAINT":"NIFTY CONSR DURBL","BERGEPAINT":"NIFTY CONSR DURBL","HAVELLS":"NIFTY CONSR DURBL","VOLTAS":"NIFTY CONSR DURBL","DIXON":"NIFTY CONSR DURBL","KALYANKJIL":"NIFTY CONSR DURBL","DMART":"NIFTY CONSR DURBL","ZOMATO":"NIFTY CONSR DURBL","INDHOTEL":"NIFTY CONSR DURBL"
}

def to_yf_ticker(sym):
    s = sym.strip().upper().replace(" ", "")
    return IDX_YF.get(s, f"{sym.strip().upper()}.NS")

def from_yf_ticker(yf_tk):
    rev = {v: k for k, v in IDX_YF.items() if not k.endswith("50")}
    return rev.get(yf_tk, yf_tk.replace(".NS", ""))

def map_real_sector(sym, raw=""):
    s, ind = sym.upper().replace(" ", ""), str(raw).lower()
    if s in IDX_YF: return "NSE INDEX"
    if s in EXACT_SEC: return EXACT_SEC[s]
    if "psu" in ind and "bank" in ind: return "NIFTY PSU BANK"
    if "bank" in ind: return "NIFTY PVT BANK"
    if any(k in ind for k in ["financ","nbfc","insur","brok","amc","invest","capital market","exchange"]): return "NIFTY FIN SERVICE"
    if any(k in ind for k in ["information technology","software","tech","computer","bpo","digital","it services"]): return "NIFTY IT"
    if any(k in ind for k in ["auto","tyre","vehicle","motor"]): return "NIFTY AUTO"
    if any(k in ind for k in ["pharma","drug","biotech"]): return "NIFTY PHARMA"
    if any(k in ind for k in ["health","hospital","diagnostic"]): return "NIFTY HEALTHCARE"
    if any(k in ind for k in ["fmcg","food","beverage","tobacco","personal","household"]): return "NIFTY FMCG"
    if any(k in ind for k in ["metal","steel","alumin","copper","zinc","mining"]): return "NIFTY METAL"
    if any(k in ind for k in ["oil","gas","petro","refin"]): return "NIFTY OIL & GAS"
    if any(k in ind for k in ["power","energy","electric","utilit","solar","wind"]): return "NIFTY ENERGY"
    if any(k in ind for k in ["realty","real estate","housing"]): return "NIFTY REALTY"
    if any(k in ind for k in ["infra","construct","capital goods","engineer","rail","port","telecom"]): return "NIFTY INFRA"
    if any(k in ind for k in ["media","entertain","broadcast"]): return "NIFTY MEDIA"
    if any(k in ind for k in ["consumer","retail","textile","apparel","jewel","durable","hotel","paint"]): return "NIFTY CONSR DURBL"
    return "NIFTY COMMODITIES"

@st.cache_data(ttl=604800)
def get_sym_sector(sym, ind_hint="", _v=2):
    s = sym.upper().replace(" ", "")
    if s in IDX_YF: return "NSE INDEX"
    if s in EXACT_SEC: return EXACT_SEC[s]
    if ind_hint: return map_real_sector(s, ind_hint)
    try:
        info = yf.Ticker(f"{s}.NS").info
        return map_real_sector(s, f"{info.get('sector','')} {info.get('industry','')}")
    except Exception: return "NIFTY COMMODITIES"
        
