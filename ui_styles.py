def style_ds_cells(row):
    tf_colors = {
        "1D": "background-color: rgba(255, 255, 255, 0.22);",
        "1W": "background-color: rgba(253, 216, 53, 0.30);",
        "1M": "background-color: rgba(67, 160, 71, 0.30);",
        "3M": "background-color: rgba(41, 182, 246, 0.30);",
        "6M": "background-color: rgba(25, 118, 210, 0.38);",
        "1Y": "background-color: rgba(142, 36, 170, 0.35);"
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
            if str(val).count("|") >= 2: bg = "background-color: rgba(142, 36, 170, 0.24);"
            elif str(val).count("|") == 1: bg = "background-color: rgba(41, 182, 246, 0.16);"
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
    
