import requests, io, re, json, urllib3, pandas as pd
from pypdf import PdfReader
urllib3.disable_warnings()

PDFS = {
    "NIFTY BANK":"ind_nifty_bank.pdf","NIFTY PVT BANK":"ind_nifty_private_bank.pdf",
    "NIFTY PSU BANK":"ind_nifty_psu_bank.pdf","NIFTY FIN SERVICE":"ind_nifty_finance.pdf",
    "NIFTY IT":"ind_nifty_it.pdf","NIFTY AUTO":"ind_nifty_auto.pdf",
    "NIFTY PHARMA":"ind_nifty_pharma.pdf","NIFTY HEALTHCARE":"ind_nifty_healthcare.pdf",
    "NIFTY FMCG":"ind_nifty_fmcg.pdf","NIFTY METAL":"ind_nifty_metal.pdf",
    "NIFTY ENERGY":"ind_nifty_energy.pdf","NIFTY OIL & GAS":"ind_nifty_oil_gas.pdf",
    "NIFTY REALTY":"ind_nifty_realty.pdf","NIFTY INFRA":"ind_nifty_infra.pdf",
    "NIFTY MEDIA":"ind_nifty_media.pdf","NIFTY CONSR DURBL":"ind_nifty_consumer_durables.pdf",
    "NIFTY COMMODITIES":"ind_nifty_commodities.pdf","NIFTY PSE":"ind_nifty_pse.pdf",
    "NIFTY 50":"ind_nifty50.pdf","NIFTY 500":"ind_nifty500.pdf"
}
CSVS = {k: v.replace("_","").replace(".pdf","list.csv") for k, v in PDFS.items()}
CSVS.update({"NIFTY FIN SERVICE":"ind_niftyfinancelist.csv","NIFTY CONSR DURBL":"ind_niftyconsumerdurableslist.csv"})

def nm(t):
    s = re.sub(r"\b(limited|ltd|india|industries|corporation|corp|company|co|the|of|and)\b","",str(t).lower())
    return re.sub(r"[^a-z0-9]","",s)

hdr = {"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
u_pdf = "".join(map(chr,[104,116,116,112,115,58,47,47,119,119,119,46,110,105,102,116,121,105,110,100,105,99,101,115,46,99,111,109,47,70,97,99,116,115,104,101,101,116,47]))
u_csv = "".join(map(chr,[104,116,116,112,115,58,47,47,119,119,119,46,110,105,102,116,121,105,110,100,105,99,101,115,46,99,111,109,47,73,110,100,101,120,67,111,110,115,116,105,116,117,101,110,116,47]))

data = {}
for sec, pfn in PDFS.items():
    cmap = {}
    try:
        rc = requests.get(f"{u_csv}{CSVS[sec]}", headers=hdr, timeout=15, verify=False)
        if rc.status_code == 200 and "Symbol" in rc.text:
            df = pd.read_csv(io.StringIO(rc.text))
            cmap = {nm(r["Company Name"]): str(r["Symbol"]).strip().upper() for _, r in df.iterrows()}
    except Exception: pass
    try:
        rp = requests.get(f"{u_pdf}{pfn}", headers={**hdr,"Referer":u_pdf}, timeout=15, verify=False)
        if rp.status_code == 200 and rp.content[:4] == b"%PDF":
            txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(rp.content)).pages)
            sec_out = {}
            for l in txt.splitlines():
                m = re.search(r"([A-Za-z][A-Za-z0-9\s\.\&\-\(\)\,]+?)\s+(\d{1,2}\.\d{2})\s*$", l.strip())
                if m:
                    raw_k, wt = m.group(1).strip(), float(m.group(2))
                    if sec in ("NIFTY 50", "NIFTY 500"): sec_out[raw_k.lower()] = wt
                    else:
                        nk = nm(raw_k)
                        sym = cmap.get(nk) or next((v for k, v in cmap.items() if nk and k and (nk in k or k in nk)), None)
                        if sym: sec_out[sym] = wt
            if sec_out: data[sec] = sec_out
    except Exception: pass

with open("nse_weights.json", "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)
    
