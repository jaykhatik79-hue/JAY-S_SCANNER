import streamlit as st, yfinance as yf

SEC_IDX = {
    "NIFTY BANK": "BANKNIFTY", "NIFTY PVT BANK": "NIFTYPVTBANK", "NIFTY PSU BANK": "CNXPSUBANK",
    "NIFTY FIN SERVICE": "CNXFINANCE", "NIFTY CAPITAL MKT": "NIFTYCAPITALMKT",
    "NIFTY IT": "CNXIT", "NIFTY AUTO": "CNXAUTO", "NIFTY PHARMA": "CNXPHARMA",
    "NIFTY HEALTHCARE": "CNXHEALTHCARE", "NIFTY FMCG": "CNXFMCG", "NIFTY METAL": "CNXMETAL",
    "NIFTY ENERGY": "CNXENERGY", "NIFTY OIL & GAS": "CNXOILGAS", "NIFTY REALTY": "CNXREALTY",
    "NIFTY INFRA": "CNXINFRA", "NIFTY MEDIA": "CNXMEDIA", "NIFTY CONSR DURBL": "CNXCONSUM",
    "NIFTY DEFENCE": "NIFTYINDDEFENCE", "NIFTY CHEMICALS": "NIFTYCHEMICALS",
    "NIFTY TOURISM": "NIFTYINDTOURISM", "NIFTY TELECOM": "CNXINFRA",
    "NIFTY RAILWAYS": "NIFTYRAILWAYS", "NIFTY LOGISTICS": "NIFTYTRANSPLOGIS",
    "NIFTY PSE": "CNXPSE", "NIFTY COMMODITIES": "CNXCOMMODITIES", "NSE INDEX": "NIFTY"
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

REALTY_SYMS = {
    "DLF","LODHA","MACROTECH","GODREJPROP","OBEROIRLTY","PRESTIGE","PHOENIXLTD","BRIGADE",
    "SOBHA","ANANTRAJ","SIGNATURE","MAHLIFE","SUNTECK","IBREALEST","EMBASSY","MINDSPACE",
    "BROOKFIELD","NEXUSSELECT","KOLTEPATIL","PURVA","ASHIANA","TARC","ARVSMART","MAXESTATES",
    "KEYSTONE","RUSTOMJEE","SUNTECK","OMAXE","PARSVNATH","UNITECH","PENINLAND","HUBTOWN",
    "VIPULLTD","ANSALAPI","ELDEHSG","GANESHHOUC","AJMERA","ARIHANTSUP","NILA","MARATHON",
    "DBREALTY","VALOREST","SHRIRAMPPS","RAYMONDREL","HEMIPROP","SURANAT&P","VASCONEQ","TEXINFRA"
}

EXACT_SEC = {
    "SBIN":"NIFTY PSU BANK","BANKBARODA":"NIFTY PSU BANK","PNB":"NIFTY PSU BANK","CANBK":"NIFTY PSU BANK","UNIONBANK":"NIFTY PSU BANK","INDIANB":"NIFTY PSU BANK","MAHABANK":"NIFTY PSU BANK","IOB":"NIFTY PSU BANK","UCOBANK":"NIFTY PSU BANK","CENTRALBK":"NIFTY PSU BANK","PSB":"NIFTY PSU BANK",
    "BEL":"NIFTY DEFENCE","HAL":"NIFTY DEFENCE","MAZDOCK":"NIFTY DEFENCE","BDL":"NIFTY DEFENCE","COCHINSHIP":"NIFTY DEFENCE","GRSE":"NIFTY DEFENCE","DATAPATTNS":"NIFTY DEFENCE","PARAS":"NIFTY DEFENCE","ASTRAMICRO":"NIFTY DEFENCE","SOLARINDS":"NIFTY DEFENCE","ZENTEC":"NIFTY DEFENCE","BEML":"NIFTY DEFENCE","MTARTECH":"NIFTY DEFENCE","DCXINDIA":"NIFTY DEFENCE","IDEAFORGE":"NIFTY DEFENCE",
    "IRCTC":"NIFTY RAILWAYS","RVNL":"NIFTY RAILWAYS","IRFC":"NIFTY RAILWAYS","IRCON":"NIFTY RAILWAYS","RITES":"NIFTY RAILWAYS","RAILTEL":"NIFTY RAILWAYS","TITAGARH":"NIFTY RAILWAYS","TEXRAIL":"NIFTY RAILWAYS","JWL":"NIFTY RAILWAYS"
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
    if s in REALTY_SYMS or any(w in s for w in ["REALTY","RLTY","PROP","ESTATE","HOUS","INFRA"]):
        if "INFRA" not in s or s in REALTY_SYMS: return "NIFTY REALTY"
    if s in EXACT_SEC: return EXACT_SEC[s]
    if any(k in ind for k in ["realty","real estate","housing","residential","commercial","property","developer","reit","township","land"]): return "NIFTY REALTY"
    if "psu" in ind and "bank" in ind: return "NIFTY PSU BANK"
    if "bank" in ind: return "NIFTY PVT BANK"
    if any(k in ind for k in ["capital market","exchange","depository","brok","amc","asset management","wealth","securities"]): return "NIFTY CAPITAL MKT"
    if any(k in ind for k in ["financ","nbfc","insur","invest","credit","lending","microfinance","holding"]): return "NIFTY FIN SERVICE"
    if any(k in ind for k in ["information technology","software","tech","computer","bpo","digital","it services","saas","cloud","data"]): return "NIFTY IT"
    if any(k in ind for k in ["auto","tyre","vehicle","motor","tractor","casting","forging","ev","battery"]): return "NIFTY AUTO"
    if any(k in ind for k in ["pharma","drug","biotech","api","formulation"]): return "NIFTY PHARMA"
    if any(k in ind for k in ["health","hospital","diagnostic","medical","clinic","surgical"]): return "NIFTY HEALTHCARE"
    if any(k in ind for k in ["hotel","resort","airline","aviation","tourism","travel","restaurant","qsr","hospitality"]): return "NIFTY TOURISM"
    if any(k in ind for k in ["fmcg","food","beverage","tobacco","personal","household","dairy","sugar","tea","coffee","brewer","edible","packaged"]): return "NIFTY FMCG"
    if any(k in ind for k in ["chemical","fertilis","agrochem","pesticide","specialty chem","dye","pigment","polymer","petrochem"]): return "NIFTY CHEMICALS"
    if any(k in ind for k in ["metal","steel","alumin","copper","zinc","mining","mineral","iron","alloy","lead"]): return "NIFTY METAL"
    if any(k in ind for k in ["oil","gas","petro","refin","lubricant","lng","lpg"]): return "NIFTY OIL & GAS"
    if any(k in ind for k in ["power","energy","electric","utilit","solar","wind","renewable","hydro","thermal"]): return "NIFTY ENERGY"
    if any(k in ind for k in ["railway","wagon","locomotive"]): return "NIFTY RAILWAYS"
    if any(k in ind for k in ["defence","aerospace","shipbuilding","explosive","ammunition"]): return "NIFTY DEFENCE"
    if any(k in ind for k in ["telecom","communication","tower","wireless","broadband"]): return "NIFTY TELECOM"
    if any(k in ind for k in ["logistic","port","shipping","courier","transport","cargo","warehouse","supply chain","marine"]): return "NIFTY LOGISTICS"
    if any(k in ind for k in ["infra","construct","capital goods","engineer","electrical equipment","cable","transformer","pump","bearing","epc","heavy"]): return "NIFTY INFRA"
    if any(k in ind for k in ["media","entertain","broadcast","film","publish","print","gaming","tv"]): return "NIFTY MEDIA"
    if any(k in ind for k in ["consumer","retail","textile","apparel","garment","jewel","durable","paint","footwear","ceramic","tile","plywood","plastic","wood","glass","furniture"]): return "NIFTY CONSR DURBL"
    if any(k in ind for k in ["cement","paper","packaging","commodit","rubber","jute","cotton"]): return "NIFTY COMMODITIES"
    return "NIFTY COMMODITIES"

@st.cache_data(ttl=604800)
def get_sym_sector(sym, ind_hint="", _v=7):
    s = sym.upper().replace(" ", "")
    if s in IDX_YF: return "NSE INDEX"
    if s in REALTY_SYMS: return "NIFTY REALTY"
    if s in EXACT_SEC: return EXACT_SEC[s]
    if ind_hint: return map_real_sector(s, ind_hint)
    for ext in [".NS", ".BO"]:
        try:
            info = yf.Ticker(f"{s}{ext}").info
            txt = f"{info.get('longName','')} {info.get('sector','')} {info.get('industry','')} {info.get('longBusinessSummary','')[:200]}"
            if txt.strip(): return map_real_sector(s, txt)
        except Exception: continue
    return map_real_sector(s, "")
    
