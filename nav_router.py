import streamlit as st
from sector_mindmap import render_mindmap
from smarteye import render_smarteye
from views import render_wl_tab
from stock_kundali import render_kundali

def render_main_router(wl, dl, u_data, uch, wch, custom_nm, cwl, k_id, hide_c_cols, wb_cfg, cd, cw, cm, col_colors):
    sec = st.radio(
        "nav",
        ["📊", "🗺️", "👁️", "📜"],
        horizontal=True,
        label_visibility="collapsed",
        key="nav_icon",
    )
    if sec == "🗺️":
        render_mindmap()
        return

    dmap = dl.get_hist(tuple(wl)) if wl else {}
    if sec == "📜":
        render_kundali(dl, uch=uch, dmap=dmap)
        return

    if not dmap:
        st.warning("Add stock symbols or names in the left sidebar.")
        return

    if sec == "👁️":
        render_smarteye(dmap, u_data, uch, wch, custom_nm, cwl, hide_c_cols, dl, col_colors)
        return

    render_wl_tab(dmap, dl, custom_nm, k_id, hide_c_cols, wb_cfg, cd, cw, cm, col_colors)
