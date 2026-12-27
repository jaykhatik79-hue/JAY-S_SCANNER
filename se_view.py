import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import urllib.request, urllib.parse, json, html, time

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
    ("#38bdf8", "rgba(56, 189, 248, 0.14)"),
    ("#a78bfa", "rgba(167, 139, 250, 0.14)"),
    ("#fbbf24", "rgba(251, 191, 36, 0.14)"),
    ("#34d399", "rgba(52, 211, 153, 0.14)"),
    ("#f472b6", "rgba(244, 114, 182, 0.14)"),
    ("#fb923c", "rgba(251, 146, 60, 0.14)"),
    ("#22d3ee", "rgba(34, 211, 238, 0.14)"),
    ("#c084fc", "rgba(192, 132, 252, 0.14)"),
    ("#facc15", "rgba(250, 204, 21, 0.14)"),
    ("#4ade80", "rgba(74, 222, 128, 0.14)"),
]

def _sec_theme(sec_name: str):
    key = str(sec_name or "OTHER").strip().upper()
    idx = sum(ord(ch) for ch in key) % len(SECTOR_PALETTE)
    return SECTOR_PALETTE[idx]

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
    cnt = dem_cnt if is_dem else sup_cnt
    ring_col = "#22c55e" if is_dem else "#ef4444"
    glow_col = "rgba(34, 197, 94, 0.55)" if is_dem else "rgba(239, 68, 68, 0.55)"
    lbl = "DEM" if is_dem else "SUP"
    return f"""
    <style>
    @keyframes pjxRingPulse {{
        0%, 100% {{ transform: scale(1); box-shadow: 0 0 8px {glow_col}; }}
        50% {{ transform: scale(1.06); box-shadow: 0 0 18px {glow_col}; }}
    }}
    .pjx-pulse-wrap {{
        display: flex; align-items: center; justify-content: center;
        height: 38px; border-radius: 10px;
        background: rgba(15, 23, 42, 0.85);
        border: 1.5px solid {ring_col};
        animation: pjxRingPulse 2.2s ease-in-out infinite;
        font-weight: 800; font-size: 13px; color: #f8fafc; gap: 6px;
    }}
    .pjx-dot {{
        width: 8px; height: 8px; border-radius: 50%;
        background: {ring_col}; box-shadow: 0 0 8px {ring_col};
    }}
    </style>
    <div class="pjx-pulse-wrap">
        <span class="pjx-dot"></span>
        <span>{lbl}: {cnt}</span>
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
_TF_SHORT_MAP = {"1D": "D", "1W": "W", "1M": "M", "3M": "Q", "6M": "HY", "1Y": "Y"}

def _inject_card_scripts():
    components.html(
        """
        <script>
        (function() {
            const doc = window.parent.document;
            if (doc._pjxSmartCheckInstalled) return;
            doc._pjxSmartCheckInstalled = true;
            let hoverTimer = null;
            doc.addEventListener('mouseover', function(e) {
                const btn = e.target && e.target.closest('button');
                if (!btn) return;
                const txt = (btn.innerText || '').trim();
                if (txt === '✅' || txt === '☑️') {
                    clearTimeout(hoverTimer);
                    hoverTimer = setTimeout(function() {
                        btn.dispatchEvent(new MouseEvent('dblclick', { bubbles: true, cancelable: true, view: window.parent }));
                        btn.click();
                    }, 2000);
                }
            }, true);
            doc.addEventListener('mouseout', function(e) {
                const btn = e.target && e.target.closest('button');
                if (btn) clearTimeout(hoverTimer);
            }, true);
        })();
        </script>
        """,
        height=0,
        width=0,
    )

def render_zone_cards(df_sub: pd.DataFrame, max_prox=None, marks: dict = None, on_mark=None, on_note=None, on_tf_checks=None, is_ignored_sec: bool = False, key_prefix: str = "act"):
    if df_sub is None or df_sub.empty:
        st.info("No matching zones in this direction.")
        return
    marks = marks or {}
    _inject_card_scripts()
    st.markdown(
        """
        <style>
        @keyframes pjxNewBadgeGlow {
            0%, 100% { box-shadow: 0 0 6px rgba(56, 189, 248, 0.55); transform: scale(1); }
            50% { box-shadow: 0 0 14px rgba(250, 204, 21, 0.85); transform: scale(1.05); }
        }
        .pjx-zcard {
            position: relative;
            border-radius: 14px;
            padding: 11px 12px 9px 12px;
            margin-bottom: 6px;
            border: 1.5px solid rgba(148, 163, 184, 0.25);
            background: rgba(15, 23, 42, 0.88);
            box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
            overflow: hidden;
            min-height: 116px;
        }
        .pjx-zcard:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 24px rgba(0, 0, 0, 0.50);
        }
        .pjx-card-front {
            transition: opacity 0.18s ease;
        }
        .pjx-card-back {
            position: absolute;
            inset: 0;
            padding: 10px 12px 9px 12px;
            background: linear-gradient(160deg, rgba(15, 23, 42, 0.98) 0%, rgba(17, 24, 39, 0.98) 100%);
            opacity: 0;
            pointer-events: none;
            transition: opacity 0.18s ease;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .pjx-zcard:hover .pjx-card-front {
            opacity: 0;
        }
        .pjx-zcard:hover .pjx-card-back {
            opacity: 1;
            pointer-events: auto;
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
        }
        .pjx-chk-pill {
            font-size: 10px; font-weight: 800; padding: 1.5px 6px; border-radius: 6px;
            background: rgba(34, 197, 94, 0.18); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.45);
        }
        .pjx-new-pill {
            font-size: 10px; font-weight: 900; padding: 1.5px 6px; border-radius: 6px;
            background: linear-gradient(135deg, #0284c7 0%, #eab308 100%);
            color: #ffffff; letter-spacing: 0.3px;
            animation: pjxNewBadgeGlow 2s ease-in-out infinite;
        }
        .pjx-sec-line {
            font-size: 11px; font-weight: 700; margin-bottom: 6px; opacity: 0.92;
            white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
        }
        .pjx-grid {
            display: grid; grid-template-columns: 1fr 1fr; gap: 4px 8px; font-size: 11.5px; color: #cbd5e1;
        }
        .pjx-val { font-weight: 800; color: #f8fafc; }
        .pjx-foot {
            margin-top: 6px; padding-top: 5px; border-top: 1px solid rgba(148, 163, 184, 0.15);
            display: flex; justify-content: space-between; align-items: center; font-size: 11px;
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
                    note_txt = str(m_info.get("note", "")).strip()
                    is_dem = int(r.get("_d", 1)) == 1
                    chk_tfs_lbl = str(r.get("_chk_tfs_lbl", "")).strip()
                    chk_tfs_list = list(r.get("_chk_tfs_list") or [])
                    is_new_zone = bool(r.get("_is_new_zone", False))
                    cur_tf_short = _TF_SHORT_MAP.get(str(r.get("TF", "")).strip().upper(), str(r.get("TF", "")).strip().upper())

                    chk_badge = f'<span class="pjx-chk-pill">✅ {html.escape(chk_tfs_lbl)}</span>' if chk_tfs_lbl else ""
                    new_badge = '<span class="pjx-new-pill">🆕 NEW</span>' if is_new_zone else ""
                    rtf_tag = f" • ⚡{r['RTF_HTF']}" if r.get("RTF_HTF") else ""
                    dp_val = float(r.get("Dist %", 0.0))
                    dp_col = "#4ade80" if abs(dp_val) <= 1.0 else ("#facc15" if abs(dp_val) <= 3.0 else "#94a3b8")
                    crt_dt = str(r.get("_created_dt", "")).strip() or "-"

                    card_html = f"""
                    <div class="pjx-zcard" style="border-color:{bord_col};background:linear-gradient(160deg, {bg_tint} 0%, rgba(15,23,42,0.94) 65%);">
                        <div class="pjx-card-front">
                            <div class="pjx-top-row">
                                <div class="pjx-stk">{_bull_bear_svg(is_dem)}<span>{html.escape(str(r['Stock']))}</span>{chk_badge}{new_badge}</div>
                                <span class="pjx-tf-pill">{html.escape(str(r['TF']))}{html.escape(rtf_tag)}</span>
                            </div>
                            <div class="pjx-sec-line" style="color:{bord_col};">{html.escape(str(r['Sector (Wt%)']))}</div>
                            <div class="pjx-grid">
                                <div>CMP: <span class="pjx-val">{r['CMP']}</span></div>
                                <div>Dist: <span class="pjx-val" style="color:{dp_col};">{dp_val}%</span></div>
                            </div>
                            <div class="pjx-foot">
                                <span style="font-weight:700;color:#e2e8f0;">{html.escape(str(r['Status']))}</span>
                                <span style="color:#94a3b8;font-size:10px;">Hover for details</span>
                            </div>
                        </div>
                        <div class="pjx-card-back">
                            <div class="pjx-top-row">
                                <span style="font-weight:800;font-size:12.5px;color:{bord_col};">{html.escape(str(r['Stock']))} • {html.escape(str(r['TF']))}</span>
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
                    </div>
                    """
                    st.markdown(card_html, unsafe_allow_html=True)

                    open_key = f"{key_prefix}_tfopen_{uid}"
                    click_ts_key = f"{key_prefix}_ckts_{uid}"
                    is_tf_open = bool(st.session_state.get(open_key, False))

                    b1, b2, b3, b4 = st.columns(4)
                    if b1.button("⭐" if is_star else "☆", key=f"{key_prefix}_st_{uid}", help="Favorite Zone", use_container_width=True):
                        if on_mark: on_mark(uid, "star", r["Stock"], r["TF"])

                    if b2.button("✅" if chk_tfs_list else "☑️", key=f"{key_prefix}_ck_{uid}", help="1-Tap: Toggle TF | 2-Tap / 2s Hover: All TFs", use_container_width=True):
                        now_t = time.time()
                        prev_t = float(st.session_state.get(click_ts_key, 0.0))
                        st.session_state[click_ts_key] = now_t
                        if (now_t - prev_t) <= 2.3:
                            st.session_state[open_key] = not is_tf_open
                            st.rerun()
                        else:
                            updated = list(chk_tfs_list)
                            if cur_tf_short in updated:
                                updated.remove(cur_tf_short)
                            elif cur_tf_short:
                                updated.append(cur_tf_short)
                            if on_tf_checks:
                                on_tf_checks(r["Stock"], updated)

                    with b3.popover("📝", help=note_txt if note_txt else "Add Note (Max 100 words)", use_container_width=True):
                        if note_txt:
                            st.caption(note_txt)
                        new_n = st.text_area("Note (max 100 words):", value=note_txt, max_chars=700, height=85, key=f"{key_prefix}_nt_{uid}")
                        if st.button("💾 Save Note", key=f"{key_prefix}_svnt_{uid}", use_container_width=True):
                            words = new_n.strip().split()
                            clean_n = " ".join(words[:100])
                            if on_note: on_note(uid, clean_n)

                    if not is_ignored_sec:
                        if b4.button("🚫", key=f"{key_prefix}_ig_{uid}", help="Move to No Interested", use_container_width=True):
                            if on_mark: on_mark(uid, "ign", r["Stock"], r["TF"])
                    else:
                        if b4.button("↩️", key=f"{key_prefix}_rs_{uid}", help="Restore Zone", use_container_width=True):
                            if on_mark: on_mark(uid, "restore", r["Stock"], r["TF"])

                    if is_tf_open:
                        with st.container(border=True):
                            h_c1, h_c2 = st.columns([3.5, 1])
                            h_c1.caption(f"**{r['Stock']}** TFs")
                            if h_c2.button("✖", key=f"{key_prefix}_tfcls_{uid}", use_container_width=True):
                                st.session_state[open_key] = False
                                st.rerun()
                            c_row1 = st.columns(3)
                            c_row2 = st.columns(3)
                            all_tf_opts = ["D", "W", "M", "Q", "HY", "Y"]
                            new_sel = []
                            for idx_t, t_opt in enumerate(all_tf_opts):
                                target_col = c_row1[idx_t] if idx_t < 3 else c_row2[idx_t - 3]
                                if target_col.checkbox(t_opt, value=(t_opt in chk_tfs_list), key=f"{key_prefix}_tfc_{uid}_{t_opt}"):
                                    new_sel.append(t_opt)
                            if set(new_sel) != set(chk_tfs_list) and on_tf_checks:
                                on_tf_checks(r["Stock"], new_sel)
