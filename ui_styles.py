def get_move_bg(val):
    v = float(val)
    if v == 0:
        return ""
    av = abs(v)
    if v > 0:
        if av >= 5.0: return "background-color: #0b4f26; color: #ffffff;"   # Deep Dark Green (Badi Move)
        elif av >= 2.5: return "background-color: #147a3d; color: #ffffff;" # Medium Deep Green
        elif av >= 1.0: return "background-color: #26a65b; color: #ffffff;" # Soft Green
        else: return "background-color: #6bd496; color: #000000;"           # Light Green (Chhoti Move)
    else:
        if av >= 5.0: return "background-color: #6e0d0d; color: #ffffff;"   # Deep Dark Red (Badi Move)
        elif av >= 2.5: return "background-color: #a61c1c; color: #ffffff;" # Medium Deep Red
        elif av >= 1.0: return "background-color: #d93838; color: #ffffff;" # Soft Red
        else: return "background-color: #f28b82; color: #000000;"           # Light Red (Chhoti Move)

def style_ds_cells(row):
    tf_colors = {
        "D": "background-color: rgba(255, 255, 255, 0.25);",
        "W": "background-color: rgba(253, 216, 53, 0.35);",
        "M": "background-color: rgba(67, 160, 71, 0.35);",
        "Q": "background-color: rgba(41, 182, 246, 0.35);",
        "HY": "background-color: rgba(25, 118, 210, 0.42);",
        "Y": "background-color: rgba(142, 36, 170, 0.40);"
    }
    styles = []
    for col in row.index:
        val, bg = row[col], ""
        if col == "Zone":
            bg = "background-color: rgba(0, 200, 83, 0.24);" if "DEMAND" in str(val) else "background-color: rgba(255, 82, 82, 0.24);"
        elif col == "TF":
            bg = tf_colors.get(str(val).strip(), "")
        elif col == "Status":
            if "IN ZONE" in str(val): bg = "background-color: rgba(255, 179, 0, 0.30);"
            elif "NEAR ZONE" in str(val): bg = "background-color: rgba(255, 213, 79, 0.18);"
            elif "FRESH" in str(val): bg = "background-color: rgba(38, 166, 154, 0.22);"
        elif col == "All Nearest Zones":
            first_tf = str(val).replace("(", "").replace(")", "").split("|")[0].strip()
            bg = tf_colors.get(first_tf, "")
        elif col == "Score":
            if "A+" in str(val): bg = "background-color: rgba(46, 125, 50, 0.28);"
            elif "(A)" in str(val): bg = "background-color: rgba(102, 187, 106, 0.16);"
        elif col == "Dist %":
            if abs(float(val)) <= 1.5: bg = "background-color: rgba(255, 193, 7, 0.24);"
            elif abs(float(val)) <= 3.0: bg = "background-color: rgba(255, 224, 130, 0.12);"
        elif col == "Risk %":
            if float(val) <= 3.0: bg = "background-color: rgba(76, 175, 80, 0.18);"
            elif float(val) > 6.0: bg = "background-color: rgba(239, 83, 80, 0.18);"
        elif col == "Leg Move %":
            vn = float(val)
            if vn > 15.0: bg = "background-color: rgba(21, 101, 192, 0.45);"
            elif vn > 10.0: bg = "background-color: rgba(41, 182, 246, 0.30);"
            else: bg = "background-color: rgba(179, 229, 252, 0.14);"
        elif col in ["Origin", "Leg-Out"] and ("Break" in str(val) or "GAP" in str(val)):
            bg = "background-color: rgba(0, 188, 212, 0.20);"
        styles.append(bg)
    return styles
    
