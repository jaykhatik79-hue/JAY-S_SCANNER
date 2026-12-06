def get_move_bg(val, white_lim=0.0):
    v = float(val)
    av = abs(v)
    if white_lim > 0 and av < white_lim: return "background-color: #ffffff; color: #000000;"
    if v == 0: return ""
    if v > 0:
        if av >= 5.0: return "background-color: #0b4f26; color: #ffffff;"
        elif av >= 2.5: return "background-color: #147a3d; color: #ffffff;"
        elif av >= 1.0: return "background-color: #26a65b; color: #ffffff;"
        else: return "background-color: #6bd496; color: #000000;"
    else:
        if av >= 5.0: return "background-color: #6e0d0d; color: #ffffff;"
        elif av >= 2.5: return "background-color: #a61c1c; color: #ffffff;"
        elif av >= 1.0: return "background-color: #d93838; color: #ffffff;"
        else: return "background-color: #f28b82; color: #000000;"

def apply_custom_3(row, base_styles, cc_use, cc_st, cc_ch, cc_pr):
    if not cc_use: return base_styles
    out = list(base_styles)
    for idx, col in enumerate(row.index):
        if col == "Stock": out[idx] = f"background-color: {cc_st};"
        elif col == "Chart": out[idx] = f"background-color: {cc_ch};"
        elif col in ["Price", "CMP"]: out[idx] = f"background-color: {cc_pr};"
    return out

def style_ds_cells(row):
    tf_c = {"D": "rgba(255,255,255,0.25)", "W": "rgba(253,216,53,0.35)", "M": "rgba(67,160,71,0.35)", "Q": "rgba(41,182,246,0.35)", "HY": "rgba(25,118,210,0.42)", "Y": "rgba(142,36,170,0.40)"}
    styles = []
    for col in row.index:
        val, bg = row[col], ""
        if col == "Zone": bg = "background-color: rgba(0,200,83,0.24);" if "DEMAND" in str(val) else "background-color: rgba(255,82,82,0.24);"
        elif col == "TF": bg = f"background-color: {tf_c[str(val).strip()]};" if str(val).strip() in tf_c else ""
        elif col == "Status":
            if "IN ZONE" in str(val): bg = "background-color: rgba(255,179,0,0.30);"
            elif "NEAR ZONE" in str(val): bg = "background-color: rgba(255,213,79,0.18);"
            elif "FRESH" in str(val): bg = "background-color: rgba(38,166,154,0.22);"
        elif col == "All Nearest Zones":
            ft = str(val).replace("(", "").replace(")", "").split("|")[0].strip()
            bg = f"background-color: {tf_c[ft]};" if ft in tf_c else ""
        elif col == "Score":
            if "A+" in str(val): bg = "background-color: rgba(46,125,50,0.28);"
            elif "(A)" in str(val): bg = "background-color: rgba(102,187,106,0.16);"
        elif col == "Dist %":
            if abs(float(val)) <= 1.5: bg = "background-color: rgba(255,193,7,0.24);"
            elif abs(float(val)) <= 3.0: bg = "background-color: rgba(255,224,130,0.12);"
        elif col == "Risk %":
            if float(val) <= 3.0: bg = "background-color: rgba(76,175,80,0.18);"
            elif float(val) > 6.0: bg = "background-color: rgba(239,83,80,0.18);"
        elif col == "Leg Move %":
            vn = float(val)
            bg = "background-color: rgba(21,101,192,0.45);" if vn > 15.0 else ("background-color: rgba(41,182,246,0.30);" if vn > 10.0 else "background-color: rgba(179,229,252,0.14);")
        elif col in ["Origin", "Leg-Out"] and ("Break" in str(val) or "GAP" in str(val)):
            bg = "background-color: rgba(0,188,212,0.20);"
        styles.append(bg)
    return styles
    
