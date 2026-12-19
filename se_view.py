import streamlit as st, pandas as pd, requests

TINTS = [("rgba(56,189,248,0.16)","#e0f2fe"),("rgba(167,139,250,0.16)","#ede9fe"),("rgba(52,211,153,0.16)","#d1fae5"),("rgba(251,191,36,0.16)","#fef3c7"),("rgba(244,114,182,0.16)","#fce7f3"),("rgba(96,165,250,0.16)","#dbeafe"),("rgba(251,146,60,0.16)","#ffedd5"),("rgba(45,212,191,0.16)","#ccfbf1")]
ALL_FIELDS = ["Stock", "Sector (Wt%)", "TF", "Zone Type", "Status", "CMP", "Proximal", "Distal", "Dist %", "Leg-Out %", "Watchlist"]
DEF_FIELDS = ["Stock", "Sector (Wt%)", "TF", "Zone Type", "Status", "CMP", "Proximal", "Dist %"]

def tg_send(tok, cid, msg):
    if not tok or not cid:
        return
    u = "".join(map(chr,[104,116,116,112,115,58,47,47,97,112,105,46,116,101,108,101,103,114,97,109,46,111,114,103,47,98,111,116])) + f"{tok}/sendMessage"
    try:
        requests.post(u, json={"chat_id":cid,"text":msg,"parse_mode":"HTML"}, timeout=5)
    except Exception:
        pass

def build_normal_msg(se, r):
    head = str(se.get("tg_head", "🚨 PRIJEX Sniper Alert")).strip()
    foot = str(se.get("tg_foot", "")).strip()
    picks = se.get("tg_fields", DEF_FIELDS)
    fmap = {"Stock":f"📌 Stock: <b>{r['Stock']}</b>","Sector (Wt%)":f"🏭 Sector: {r['Sector (Wt%)']}","TF":f"⏱️ Timeframe: <b>{r['TF']}</b>","Zone Type":f"📊 Zone: {'🟢 DEMAND' if r['_d']==1 else '🔴 SUPPLY'}","Status":f"🔥 Status: <b>{r['Status']}</b>","CMP":f"💰 CMP: ₹{r['CMP']:.2f}","Proximal":f"🎯 Proximal: ₹{r['Proximal']:.2f}","Distal":f"🛡️ Distal: ₹{r['Distal']:.2f}","Dist %":f"📏 Distance: {r['Dist %']:+.2f}%","Leg-Out %":f"🚀 Leg-Out: {r['Leg-Out %']:.2f}%","Watchlist":f"📋 Watchlist: {r.get('Watchlist','')}"}
    lines = ([f"<b>{head}</b>", ""] if head else []) + [fmap[k] for k in ALL_FIELDS if k in picks and k in fmap]
    if foot: lines += ["", foot]
    return "\n".join(lines)

def _cell_css(c, val, col_colors, tint):
    if col_colors.get(c): return f"background-color:{col_colors[c]};color:#ffffff;font-weight:600"
    if c in ("Stock", "Sector (Wt%)") and tint: return f"background-color:{tint[0]};color:{tint[1]};font-weight:600"
    if c == "Dist %":
        v = abs(float(val))
        return "background-color:#065f46;color:#fff;font-weight:700" if v <= 0.5 else ("background-color:#1e3a8a;color:#fff" if v <= 1.5 else "")
    if c == "Leg-Out %" and float(val) >= 15.0: return "background-color:#14532d;color:#86efac;font-weight:600"
    return ""

def style_se(df, col_colors, tint_map):
    disp = df.drop(columns=["_sec_raw"], errors="ignore")
    def _row(r):
        tint = tint_map.get(str(df.loc[r.name, "_sec_raw"]))
        return [_cell_css(c, r[c], col_colors, tint) for c in r.index]
    return disp.style.apply(_row, axis=1).format({"CMP":"{:.2f}","Proximal":"{:.2f}","Distal":"{:.2f}","Dist %":"{:+.2f}","Leg-Out %":"{:.2f}"})

def prep_tab(sub):
    if sub.empty: return sub, {}
    cnts = sub["_sec_raw"].value_counts().to_dict()
    sub = sub.copy()
    sub["_gc"] = sub["_sec_raw"].map(lambda s: cnts.get(s, 1) if s != "OTHER" else 0)
    grps = [s for s, c in cnts.items() if s != "OTHER" and c >= 2]
    tmap = {s: TINTS[i % len(TINTS)] for i, s in enumerate(grps)}
    sub["Sector (Wt%)"] = [f"{w} ({g}x)" if g >= 2 else w for w, g in zip(sub["Sector (Wt%)"], sub["_gc"])]
    sub = sub.sort_values(["_gc","_sec_raw","_is_idx","_wt","_ad"], ascending=[False,True,True,False,True]).reset_index(drop=True)
    return sub[["Stock","Sector (Wt%)","TF","Status","CMP","Proximal","Distal","Dist %","Leg-Out %","Watchlist","_sec_raw"]], tmap
    
