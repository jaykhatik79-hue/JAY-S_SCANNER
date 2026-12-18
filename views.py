import streamlit as st
from ui_styles import get_move_bg

ALL_SECTORS = ["All","NIFTY IT","NIFTY BANK","NIFTY AUTO","NIFTY PHARMA","NIFTY FMCG","NIFTY METAL","NIFTY ENERGY","NIFTY REALTY","NIFTY INFRA","NIFTY MEDIA","NIFTY PSU BANK","NIFTY PVT BANK","NIFTY FIN SERVICE","NIFTY CONSUMPTION","NIFTY HEALTHCARE","NIFTY OIL & GAS","NIFTY CHEMICALS","NIFTY DEFENCE","NIFTY COMMODITIES","NIFTY CPSE","NIFTY PSE","NIFTY MNC","NIFTY SERVICE","NIFTY CONSUMER DURABLES","NIFTY CAPITAL MARKETS"]

def render_wl_tab(dmap, dl, custom_nm, k_id, hide_c_cols, wb_cfg, cd, cw, cm, col_colors=None):
    col_colors = col_colors or {}
    df = dl.candle_df(dmap, cd, cw, cm)
    if df is None or df.empty: st.warning("No valid data loaded."); return
    df["Sector"] = df.get("Sector", "NIFTY").fillna("NIFTY").astype(str)
    sec_opts = list(dict.fromkeys(ALL_SECTORS + sorted(df["Sector"].unique().tolist())))
    st.session_state.setdefault(f"wl_sec_{k_id}", "All")
    with st.expander(f"⚙️ {custom_nm} • Sector, Trend & Sort Filters"):
        c_f1, c_f2, c_f3 = st.columns(3)
        p_wsec = c_f1.selectbox("Sector:", sec_opts, index=None, placeholder=f"Active: {st.session_state[f'wl_sec_{k_id}']}", key=f"wsec_{k_id}")
        if p_wsec: st.session_state[f"wl_sec_{k_id}"] = p_wsec
        flt = c_f2.selectbox("Trend Filter:", ["All", "3W Green (W0,W-1,W-2 > 0)", "2M Green (M0,M-1 > 0)", "Vol Spike >= 1.5x"], key=f"flt_{k_id}")
        sort_m = c_f3.selectbox("Sort Order:", ["All", "🚀 Top Gainers", "🔻 Top Losers"], key=f"srt_{k_id}")
    if st.session_state[f"wl_sec_{k_id}"] != "All": df = df[df["Sector"] == st.session_state[f"wl_sec_{k_id}"]]
    if flt == "3W Green (W0,W-1,W-2 > 0)": df = df[(df["W0%"]>0)&(df["W-1%"]>0)&(df["W-2%"]>0)]
    elif flt == "2M Green (M0,M-1 > 0)": df = df[(df["M0%"]>0)&(df["M-1%"]>0)]
    elif flt == "Vol Spike >= 1.5x": df = df[df["Vol(x)"]>=1.5]
    def show_t(data, sc, cols, w_lim=0.0):
        vc = [c for c in cols if c in data.columns and c not in hide_c_cols and not any(h in c for h in hide_c_cols if h.startswith("-"))]
        t = data.sort_values(sc, ascending=(sort_m == "🔻 Top Losers")).head(30 if sort_m != "All" else len(data))
        pc = [c for c in vc if "%" in c and c != "52W High%"]
        def _row_st(r):
            out = []
            for c in r.index:
                if col_colors.get(c): out.append(f"background-color:{col_colors[c]};color:#ffffff;font-weight:600")
                elif c in ["Stock","Price"]: out.append(get_move_bg(r[sc], 0.0))
                elif c in pc: out.append(get_move_bg(r[c], w_lim))
                else: out.append("")
            return out
        st.dataframe(t[vc].style.apply(_row_st, axis=1).format(precision=2), use_container_width=True, height=580)
    t1, t2, t3, t4, t5, t6 = st.tabs(["1️⃣ Daily", "2️⃣ Weekly", "3️⃣ Monthly", "4️⃣ Quarterly", "5️⃣ Half-Yr", "6️⃣ Yearly"])
    b, sn = ["Stock","Sector","Price"], lambda p, n: [f"{p}0%"] + [f"{p}-{i}%" for i in range(1, n + 1)]
    with t1: show_t(df, "D0%", b + sn("D", 10) + ["Vol(x)","52W High%",f"Last {cd}D%",f"Last {cw}W%",f"Last {cm}M%"], wb_cfg["D"])
    with t2: show_t(df, "W0%", b + sn("W", 6), wb_cfg["W"])
    with t3: show_t(df, "M0%", b + sn("M", 6), wb_cfg["M"])
    with t4: show_t(df, "Q0%", b + sn("Q", 6), wb_cfg["Q"])
    with t5: show_t(df, "HY0%", b + sn("HY", 6), wb_cfg["HY"])
    with t6: show_t(df, "Y0%", b + sn("Y", 6), wb_cfg["Y"])
        
