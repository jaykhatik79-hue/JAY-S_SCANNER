import streamlit as st
import pandas as pd
import urllib.request, urllib.parse, json, html

ALL_FIELDS = [
    "Direction (DEMAND/SUPPLY)",
    "Timeframe (TF)",
    "Proximal Price",
    "Distal Price",
    "CMP (Current Price)",
    "Distance %",
    "Leg-Out %",
    "Status (In Zone / Fresh)",
    "Sector & Weightage",
    "Watchlist Name",
]
DEF_FIELDS = [
    "Direction (DEMAND/SUPPLY)",
    "Timeframe (TF)",
    "Proximal Price",
    "Distal Price",
    "CMP (Current Price)",
    "Distance %",
    "Sector & Weightage",
]

SECTOR_PALETTE = [
    ("#38bdf8", "rgba(56, 189, 248, 0.22)"),
    ("#a78bfa", "rgba(167, 139, 250, 0.22)"),
    ("#fbbf24", "rgba(251, 191, 36, 0.22)"),
    ("#34d399", "rgba(52, 211, 153, 0.22)"),
    ("#f472b6", "rgba(244, 114, 182, 0.22)"),
    ("#fb923c", "rgba(251, 146, 60, 0.22)"),
    ("#22d3ee", "rgba(34, 211, 238, 0.22)"),
    ("#c084fc", "rgba(192, 132, 252, 0.22)"),
    ("#facc15", "rgba(250, 204, 21, 0.22)"),
    ("#4ade80", "rgba(74, 222, 128, 0.22)"),
]

def _sec_theme_idx(sec_name: str) -> int:
    key = str(sec_name or "OTHER").strip().upper()
    return sum(ord(ch) for ch in key) % len(SECTOR_PALETTE)

def _sec_theme(sec_name: str):
    return SECTOR_PALETTE[_sec_theme_idx(sec_name)]

def make_zone_uid(r) -> str:
    d_lbl = "DEM" if int(r.get("_d", 1)) == 1 else "SUP"
    stk = str(r.get("Stock", "")).strip().upper()
    tf = str(r.get("TF", "")).strip().upper()
    px = f"{float(r.get('Proximal', 0.0)):.2f}"
    ds = f"{float(r.get('Distal', 0.0)):.2f}"
    return f"{stk}|{tf}|{d_lbl}|{px}|{ds}"

def tg_send(tok, cid, msg):
    tok, cid = str(tok or "").strip(), str(cid or "").strip()
    if not tok or not cid:
        return False
    try:
        url = f"https://telegram.org{tok}/sendMessage"
        data = urllib.parse.urlencode({"chat_id": cid, "text": msg, "parse_mode": "HTML"}).encode("utf-8")
        urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=6)
        return True
    except Exception:
        return False

def build_normal_msg(se, r):
    flds = se.get("tg_fields", DEF_FIELDS)
    head = str(se.get("tg_head", "🚨 PRIJEX Sniper Alert")).strip()
    foot = str(se.get("tg_foot", "")).strip()
    is_dem = int(r["_d"]) == 1
    d_str = "🟢 DEMAND (BUY ZONE)" if is_dem else "🔴 SUPPLY (SELL ZONE)"
    lines = [f"<b>{head}</b>", f"📌 <b>Stock:</b> <code>{r['Stock']}</code>"]
    if "Direction (DEMAND/SUPPLY)" in flds: lines.append(f"🧭 <b>Direction:</b> {d_str}")
    if "Timeframe (TF)" in flds: lines.append(f"⏱ <b>Timeframe:</b> <code>{r['TF']}</code>")
    if "Proximal Price" in flds: lines.append(f"🎯 <b>Proximal (Entry):</b> <code>{r['Proximal']}</code>")
    if "Distal Price" in flds: lines.append(f"🛑 <b>Distal (SL):</b> <code>{r['Distal']}</code>")
    if "CMP (Current Price)" in flds: lines.append(f"💹 <b>CMP:</b> <code>{r['CMP']}</code>")
    if "Distance %" in flds: lines.append(f"📏 <b>Distance %:</b> <code>{r['Dist %']}%</code>")
    if "Leg-Out %" in flds: lines.append(f"🚀 <b>Leg-Out %:</b> <code>{r.get('Leg-Out %', 0)}%</code>")
    if "Status (In Zone / Fresh)" in flds: lines.append(f"🔥 <b>Status:</b> {r['Status']}")
    if "Sector & Weightage" in flds: lines.append(f"🏭 <b>Sector:</b> {r['Sector (Wt%)']}")
    if "Watchlist Name" in flds: lines.append(f"📋 <b>Watchlist:</b> {r['Watchlist']}")
    if foot: lines.append(f"\n<i>{foot}</i>")
    return "\n".join(lines)

def render_pulse_ring(dem_cnt: int, sup_cnt: int, active_dir: str = "DEMAND") -> str:
    is_dem = (str(active_dir).upper() == "DEMAND")
    ring_col = "#22c55e" if is_dem else "#ef4444"
    glow_col = "rgba(34, 197, 94, 0.50)" if is_dem else "rgba(239, 68, 68, 0.50)"
    return f"""
    <style>
    @keyframes pjxRingPulse {{
        0%, 100% {{ transform: scale(1); box-shadow: 0 0 8px {glow_col}; }}
        50% {{ transform: scale(1.03); box-shadow: 0 0 16px {glow_col}; }}
    }}
    .pjx-pulse-wrap {{
        display: flex; align-items: center; justify-content: center;
        height: 38px; border-radius: 10px; padding: 0 8px;
        background: rgba(15, 23, 42, 0.88);
        border: 1.5px solid {ring_col};
        animation: pjxRingPulse 2.4s ease-in-out infinite;
        font-weight: 800; font-size: 11.5px; color: #f8fafc; gap: 6px;
        white-space: nowrap;
    }}
    .pjx-dem-txt {{ color: #4ade80; font-weight: 900; }}
    .pjx-sup-txt {{ color: #f87171; font-weight: 900; }}
    .pjx-sep {{ color: #64748b; }}
    </style>
    <div class="pjx-pulse-wrap">
        <span class="pjx-dem-txt">DEM: {dem_cnt}</span>
        <span class="pjx-sep">|</span>
        <span class="pjx-sup-txt">SUP: {sup_cnt}</span>
    </div>
    """

def render_rocket_bg(dem_cnt: int, sup_cnt: int):
    is_bull = (dem_cnt >= sup_cnt)
    trail_col = "rgba(34, 197, 94, 0.38)" if is_bull else "rgba(239, 68, 68, 0.38)"
    head_col = "#4ade80" if is_bull else "#f87171"
    anim_name = "pjxRocketUp" if is_bull else "pjxRocketDown"
    st.markdown(
        f"""
        <style>
        @keyframes pjxRocketUp {{
            0% {{ transform: translateY(110vh) scale(0.8); opacity: 0; }}
            15% {{ opacity: 0.75; }}
            85% {{ opacity: 0.75; }}
            100% {{ transform: translateY(-20vh) scale(1.1); opacity: 0; }}
        }}
        @keyframes pjxRocketDown {{
            0% {{ transform: translateY(-20vh) scale(0.8); opacity: 0; }}
            15% {{ opacity: 0.75; }}
            85% {{ opacity: 0.75; }}
            100% {{ transform: translateY(110vh) scale(1.1); opacity: 0; }}
        }}
        .pjx-rocket-layer {{
            position: fixed; inset: 0; pointer-events: none; z-index: 0; overflow: hidden;
        }}
        .pjx-streak {{
            position: absolute; width: 2.5px; height: 110px; border-radius: 999px;
            background: linear-gradient(to {"bottom" if is_bull else "top"}, {head_col}, {trail_col}, transparent);
            box-shadow: 0 0 10px {trail_col};
            animation: {anim_name} linear infinite;
        }}
        </style>
        <div class="pjx-rocket-layer">
            <div class="pjx-streak" style="left:12%;animation-duration:5.5s;animation-delay:0.2s;"></div>
            <div class="pjx-streak" style="left:31%;animation-duration:6.8s;animation-delay:1.8s;"></div>
            <div class="pjx-streak" style="left:54%;animation-duration:5.1s;animation-delay:0.9s;"></div>
            <div class="pjx-streak" style="left:76%;animation-duration:7.2s;animation-delay:2.4s;"></div>
            <div class="pjx-streak" style="left:90%;animation-duration:6.0s;animation-delay:1.1s;"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

def _bull_bear_svg(is_dem: bool) -> str:
    if is_dem:
        return '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#4ade80" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7c1-3 4-4 6-2l2 2 2-2c2-2 5-1 6 2"/><path d="M6 10c0 5 3 9 6 9s6-4 6-9"/><circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/><path d="M10 15.5h4"/></svg>'
    return '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#f87171" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><path d="M5 11c0 5 3 9 7 9s7-4 7-9c0-3-3-5-7-5s-7 2-7 5z"/><circle cx="9.5" cy="11.5" r="1"/><circle cx="14.5" cy="11.5" r="1"/><path d="M10 15.5c1 .8 3 .8 4 0"/></svg>'
def render_zone_cards(df_sub: pd.DataFrame, max_prox=None, marks: dict = None, on_mark=None, on_note=None, on_remove_wl=None, is_ignored_sec: bool = False, key_prefix: str = "act"):
    if df_sub is None or df_sub.empty:
        st.info("No matching zones in this direction.")
        return
    marks = marks or {}
    st.markdown(
        """
        <style>
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.pjx-in-card),
        div[data-testid="stColumn"] div[data-testid="stVerticalBlock"]:has(.pjx-in-card) {
            border-radius: 15px !important;
            padding: 8px 9px 7px 9px !important;
            margin-bottom: 10px !important;
            background: rgba(15, 23, 42, 0.94) !important;
            box-shadow: 0 8px 22px rgba(0, 0, 0, 0.48), inset 0 1px 0 rgba(255, 255, 255, 0.08) !important;
            transition: transform 0.2s ease, box-shadow 0.2s ease !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.pjx-in-card):hover,
        div[data-testid="stColumn"] div[data-testid="stVerticalBlock"]:has(.pjx-in-card):hover {
            transform: translateY(-3px) !important;
            box-shadow: 0 14px 30px rgba(0, 0, 0, 0.65) !important;
        }
        .pjx-in-card {
            border-radius: 11px;
            padding: 9px 10px 7px 10px;
            margin-bottom: 6px;
        }
        .pjx-top-row {
            display: flex; align-items: center; justify-content: space-between; gap: 4px; margin-bottom: 5px;
        }
        .pjx-stk {
            font-weight: 800; font-size: 14.5px; color: #f8fafc; letter-spacing: 0.3px;
            display: flex; align-items: center; gap: 5px; flex-wrap: wrap;
        }
        .pjx-tf-pill {
            font-size: 10.5px; font-weight: 800; padding: 2px 7px; border-radius: 6px;
            background: rgba(56, 189, 248, 0.18); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.40);
            white-space: nowrap;
        }
        .pjx-coinc-txt { color: #fde047; font-weight: 900; }
        .pjx-new-pill {
            font-size: 9.5px; font-weight: 700; padding: 1px 5px; border-radius: 5px;
            background: rgba(56, 189, 248, 0.14); color: #93c5fd; border: 1px solid rgba(56, 189, 248, 0.32);
            letter-spacing: 0.3px;
        }
        .pjx-sec-line {
            font-size: 11px; font-weight: 700; margin-bottom: 6px; opacity: 0.96;
            white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
        }
        .pjx-grid {
            display: grid; grid-template-columns: 1fr 1fr; gap: 4px 8px; font-size: 11.5px; color: #cbd5e1;
        }
        .pjx-val { font-weight: 800; color: #f8fafc; }
        .pjx-foot {
            margin-top: 6px; padding-top: 4px; border-top: 1px solid rgba(148, 163, 184, 0.18);
            display: flex; justify-content: space-between; align-items: center; font-size: 11px;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.pjx-in-card) [data-testid="stCheckbox"] label p,
        div[data-testid="stColumn"] div[data-testid="stVerticalBlock"]:has(.pjx-in-card) [data-testid="stCheckbox"] label p {
            font-size: 11.5px !important;
            font-weight: 700 !important;
            color: #e2e8f0 !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.pjx-in-card) [data-testid="stPopover"] button,
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.pjx-in-card) button[kind="secondary"],
        div[data-testid="stColumn"] div[data-testid="stVerticalBlock"]:has(.pjx-in-card) [data-testid="stPopover"] button,
        div[data-testid="stColumn"] div[data-testid="stVerticalBlock"]:has(.pjx-in-card) button[kind="secondary"] {
            padding: 1px 6px !important;
            min-height: 26px !important;
            height: 26px !important;
            font-size: 12px !important;
            background: rgba(30, 41, 59, 0.85) !important;
            border: 1px solid rgba(148, 163, 184, 0.28) !important;
            border-radius: 7px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    df_sorted = df_sub.copy()
    df_sorted["_sec_grp"] = df_sorted["_sec_raw"].fillna("OTHER").astype(str).str.upper()
    sec_order = (
        df_sorted.groupby("_sec_grp", sort=False)["_ad"].min().sort_values(ascending=True).index.tolist()
    )

    for sec_name in sec_order:
        grp = df_sorted[df_sorted["_sec_grp"] == sec_name].sort_values(by=["_ad", "Stock"], ascending=[True, True])
        bord_col, bg_tint = _sec_theme(sec_name)
        st.markdown(
            f"<div style='font-size:12px;font-weight:800;color:{bord_col};margin:8px 0 4px 2px;letter-spacing:0.4px;'>▸ {html.escape(sec_name)} ({len(grp)})</div>",
            unsafe_allow_html=True,
        )
        items = [row.to_dict() for _, row in grp.iterrows()]
        for start in range(0, len(items), 5):
            cols = st.columns(5)
            for idx_c, r in enumerate(items[start : start + 5]):
                with cols[idx_c]:
                    uid = r.get("_uid") or make_zone_uid(r)
                    m_info = marks.get(uid, {})
                    is_star = bool(m_info.get("star", False))
                    is_chk = bool(m_info.get("chk", False))
                    note_txt = str(m_info.get("note", "")).strip()
                    is_dem = int(r.get("_d", 1)) == 1
                    is_new_zone = bool(r.get("_is_new_zone", False))
                    coinc_ltf = str(r.get("_coinc_ltf", "")).strip()
                    flip_k = f"{key_prefix}_flip_{uid}"
                    is_flipped = bool(st.session_state.get(flip_k, False))

                    star_tag = "⭐ " if is_star else ""
                    new_badge = '<span class="pjx-new-pill">NEW</span>' if is_new_zone else ""
                    coinc_html = f'<span class="pjx-coinc-txt"> + {html.escape(coinc_ltf)}</span>' if coinc_ltf else ""
                    rtf_tag = f" • ⚡{r['RTF_HTF']}" if r.get("RTF_HTF") else ""
                    dp_val = float(r.get("Dist %", 0.0))
                    dp_col = "#4ade80" if abs(dp_val) <= 1.0 else ("#facc15" if abs(dp_val) <= 3.0 else "#94a3b8")
                    crt_dt = str(r.get("_created_dt", "")).strip() or "-"
                    box_style = f"border:1.5px solid {bord_col};background:linear-gradient(155deg, {bg_tint} 0%, rgba(15,23,42,0.92) 78%);box-shadow:0 4px 14px {bg_tint}, inset 0 1px 0 rgba(255,255,255,0.12);"

                    with st.container(border=True):
                        if not is_flipped:
                            card_html = f"""
                            <div class="pjx-in-card" style="{box_style}">
                                <div class="pjx-top-row">
                                    <div class="pjx-stk">{_bull_bear_svg(is_dem)}<span>{star_tag}{html.escape(str(r['Stock']))}</span>{new_badge}</div>
                                    <span class="pjx-tf-pill">{html.escape(str(r['TF']))}{coinc_html}{html.escape(rtf_tag)}</span>
                                </div>
                                <div class="pjx-sec-line" style="color:{bord_col};">{html.escape(str(r['Sector (Wt%)']))}</div>
                                <div class="pjx-grid">
                                    <div>CMP: <span class="pjx-val">{r['CMP']}</span></div>
                                    <div>Dist: <span class="pjx-val" style="color:{dp_col};">{dp_val}%</span></div>
                                </div>
                                <div class="pjx-foot">
                                    <span style="font-weight:700;color:#e2e8f0;">{html.escape(str(r['Status']))}</span>
                                    <span style="color:#94a3b8;font-size:10px;">Tap ℹ️ for levels</span>
                                </div>
                            </div>
                            """
                        else:
                            card_html = f"""
                            <div class="pjx-in-card" style="{box_style}">
                                <div class="pjx-top-row">
                                    <span style="font-weight:800;font-size:12.5px;color:{bord_col};">{html.escape(str(r['Stock']))} • {html.escape(str(r['TF']))}{coinc_html}</span>
                                    <span style="font-size:10px;color:#94a3b8;">{html.escape(crt_dt)}</span>
                                </div>
                                <div class="pjx-grid">
                                    <div>Prox: <span class="pjx-val" style="color:#38bdf8;">{r['Proximal']}</span></div>
                                    <div>Distal: <span class="pjx-val" style="color:#f87171;">{r['Distal']}</span></div>
                                    <div>LO: <span class="pjx-val">{r.get('Leg-Out %', 0)}%</span></div>
                                    <div>WL: <span class="pjx-val">{html.escape(str(r.get('Watchlist', ''))[:10])}</span></div>
                                </div>
                                <div class="pjx-foot">
                                    <span style="color:#cbd5e1;">CMP: <b>{r['CMP']}</b></span>
                                    <span style="color:{dp_col};font-weight:800;">{dp_val}%</span>
                                </div>
                            </div>
                            """
                        st.markdown(card_html, unsafe_allow_html=True)

                        c_chk, c_inf, c_menu = st.columns([1.8, 0.7, 0.75])
                        new_chk_val = c_chk.checkbox(
                            "Done" if is_chk else "Check",
                            value=is_chk,
                            key=f"{key_prefix}_chkbox_{uid}",
                        )
                        if bool(new_chk_val) != is_chk:
                            if on_mark:
                                on_mark(uid, "chk")

                        if c_inf.button("🔙" if is_flipped else "ℹ️", key=f"{key_prefix}_flp_{uid}", help="Show/Hide Zone Levels", use_container_width=True):
                            st.session_state[flip_k] = not is_flipped
                            st.rerun()

                        menu_lbl = f"⋮{'⭐' if is_star else ''}{'📝' if note_txt else ''}"
                        with c_menu.popover(menu_lbl, use_container_width=True):
                            if st.button("⭐ Remove Favorite" if is_star else "☆ Add Favorite", key=f"{key_prefix}_st_{uid}", use_container_width=True):
                                if on_mark: on_mark(uid, "star")
                            if not is_ignored_sec:
                                if st.button("🚫 No Interested", key=f"{key_prefix}_ig_{uid}", use_container_width=True):
                                    if on_mark: on_mark(uid, "ign")
                            else:
                                if st.button("↩️ Restore Zone", key=f"{key_prefix}_rs_{uid}", use_container_width=True):
                                    if on_mark: on_mark(uid, "restore")
                            st.markdown("---")
                            if note_txt:
                                st.caption(f"📝 {note_txt}")
                            new_n = st.text_area("Note (max 100 words):", value=note_txt, max_chars=700, height=75, key=f"{key_prefix}_nt_{uid}")
                            if st.button("💾 Save Note", key=f"{key_prefix}_svnt_{uid}", use_container_width=True):
                                words = new_n.strip().split()
                                clean_n = " ".join(words[:100])
                                if on_note: on_note(uid, clean_n)
                            st.markdown("---")
                            cfm_k = f"{key_prefix}_rmcfm_{uid}"
                            if not st.session_state.get(cfm_k, False):
                                if st.button("🗑️ Remove from Watchlist", key=f"{key_prefix}_rm1_{uid}", use_container_width=True):
                                    st.session_state[cfm_k] = True
                                    st.rerun()
                            else:
                                st.warning(f"Confirm to remove **{r['Stock']}** from Watchlist?")
                                c_y, c_n = st.columns(2)
                                if c_y.button("✅ Confirm", key=f"{key_prefix}_rmy_{uid}", type="primary", use_container_width=True):
                                    st.session_state[cfm_k] = False
                                    if on_remove_wl: on_remove_wl(r["Stock"])
                                if c_n.button("✖ Cancel", key=f"{key_prefix}_rmn_{uid}", use_container_width=True):
                                    st.session_state[cfm_k] = False
                                    st.rerun()
