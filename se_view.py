import html
import urllib.request
import json
import pandas as pd
import streamlit as st

ALL_FIELDS = [
    "Direction (DEMAND/SUPPLY)",
    "Timeframe (TF)",
    "Proximal Price",
    "Distal Price",
    "CMP (Current Price)",
    "Distance %",
    "Leg-Out %",
    "Sector & Weightage",
    "Zone Status",
    "HTF Reaction (RTF)",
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

PASTEL_THEMES = [
    ("#12383b", "#267d82", "#5eead4"),
    ("#1c284c", "#3b5998", "#93c5fd"),
    ("#331c47", "#733ea3", "#d8b4fe"),
    ("#143b29", "#2b855b", "#6ee7b7"),
    ("#423012", "#996f24", "#fcd34d"),
    ("#451929", "#9e385d", "#fda4af"),
    ("#13334c", "#296fa6", "#7dd3fc"),
    ("#2c3814", "#68852b", "#bef264"),
    ("#452315", "#a14e2c", "#fdba74"),
    ("#163842", "#2e7c94", "#67e8f9"),
    ("#3d1839", "#8f3485", "#f0abfc"),
    ("#383214", "#85762b", "#fde047"),
]

BULL_SVG = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#34d399" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5c0 3 2 5 5 5h6c3 0 5-2 5-5"/><path d="M7 10l-1 5 4 4h4l4-4-1-5"/><path d="M9.5 14h.01M14.5 14h.01"/><path d="M10 17h4"/></svg>'
BEAR_SVG = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#fb7185" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.2"/><circle cx="18" cy="6" r="2.2"/><path d="M5 10a7 7 0 0 1 14 0v4a6 6 0 0 1-6 6h-2a6 6 0 0 1-6-6v-4z"/><path d="M9.5 12.5h.01M14.5 12.5h.01"/><path d="M10.5 16h3l-1.5 1.5z"/></svg>'

def tg_send(tok: str, cid: str, msg: str) -> tuple[bool, str]:
    tok, cid = (tok or "").strip(), (cid or "").strip()
    if not tok or not cid:
        return False, "Missing Bot Token or Chat ID"
    try:
        base_url = "https://api." + "telegram.org/bot" + tok + "/sendMessage"
        payload = json.dumps({"chat_id": cid, "text": msg, "parse_mode": "HTML", "disable_web_page_preview": True}).encode("utf-8")
        req = urllib.request.Request(base_url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return (True, "Sent") if data.get("ok") else (False, str(data.get("description", "Telegram API Error")))
    except Exception as exc:
        return False, str(exc)

def build_normal_msg(se: dict, r: dict) -> str:
    head = (se.get("tg_head") or "⚡ PRIJEX SmartEye Zone Alert").strip()
    foot = (se.get("tg_foot") or "").strip()
    fields = se.get("tg_fields") or DEF_FIELDS
    sym = html.escape(str(r.get("Stock", "")))
    d_raw = str(r.get("_d", r.get("Dir", "DEMAND"))).upper()
    icon = "🟢" if "DEMAND" in d_raw else "🔴"
    lines = [f"<b>{html.escape(head)}</b>", f"{icon} <b>{sym}</b>"]
    fmap = {
        "Direction (DEMAND/SUPPLY)": f"• <b>Type:</b> {html.escape(d_raw)}",
        "Timeframe (TF)": f"• <b>TF:</b> {html.escape(str(r.get('TF', '')))}",
        "Proximal Price": f"• <b>Proximal:</b> {html.escape(str(r.get('Proximal', '')))}",
        "Distal Price": f"• <b>Distal:</b> {html.escape(str(r.get('Distal', '')))}",
        "CMP (Current Price)": f"• <b>CMP:</b> {html.escape(str(r.get('CMP', '')))}",
        "Distance %": f"• <b>Distance:</b> {html.escape(str(r.get('Dist %', '')))}%",
        "Leg-Out %": f"• <b>Leg-Out:</b> {html.escape(str(r.get('Leg-Out %', '')))}%",
        "Sector & Weightage": f"• <b>Sector:</b> {html.escape(str(r.get('Sector (Wt%)', r.get('Sector', ''))))}",
        "Zone Status": f"• <b>Status:</b> {html.escape(str(r.get('Status', '')))}",
        "HTF Reaction (RTF)": f"• <b>HTF Support:</b> {html.escape(str(r.get('RTF_HTF', 'None')))}",
        "Watchlist Name": f"• <b>Watchlist:</b> {html.escape(str(r.get('Watchlist', '')))}",
    }
    for f in fields:
        if f in fmap:
            if f == "HTF Reaction (RTF)" and not r.get("RTF_HTF"):
                continue
            lines.append(fmap[f])
    if foot:
        lines.append(f"\n<i>{html.escape(foot)}</i>")
    return "\n".join(lines)
def _clean_sec_name(sec_raw: str) -> str:
    s = str(sec_raw or "OTHER").strip()
    if "•" in s:
        s = s.split("•")[0].strip()
    if "(" in s:
        s = s.split("(")[0].strip()
    return s or "OTHER"

def _extract_sec_wt(sec_raw: str, row: dict) -> str:
    if row.get("Sec_Wt") not in (None, "", "None"):
        return f"{row.get('Sec_Wt')}%"
    s = str(sec_raw or "")
    if "•" in s and "%" in s:
        return s.split("•")[-1].strip()
    return s.split("(")[-1].replace(")", "").strip() if ("(" in s and "%" in s) else "—"

def group_by_sector(df: pd.DataFrame, max_prox: float | None = None) -> tuple[pd.DataFrame, dict]:
    if df is None or df.empty:
        return pd.DataFrame(), {}
    work = df.copy()
    sec_col = "Sector (Wt%)" if "Sector (Wt%)" in work.columns else "Sector"
    if sec_col not in work.columns:
        work["Sector"], sec_col = "GENERAL", "Sector"
    work["_dist_num"] = pd.to_numeric(work.get("Dist %", 999.0), errors="coerce").fillna(999.0)
    work["_abs_dist"] = work["_dist_num"].abs()
    if max_prox is not None:
        in_z = work["In_Zone"].fillna(False).astype(bool) if "In_Zone" in work.columns else (work["_dist_num"] <= 0)
        work = work[in_z | (work["_abs_dist"] <= float(max_prox))].copy()
        if work.empty:
            return pd.DataFrame(), {}
    if "Stock" in work.columns:
        work = work.sort_values(by=["_abs_dist", "Stock"], ascending=[True, True]).drop_duplicates(subset=["Stock"], keep="first").copy()
    work["_sec_clean"] = work[sec_col].apply(_clean_sec_name)
    work["_sec_cnt"] = work["_sec_clean"].map(work["_sec_clean"].value_counts().to_dict())
    work = work.sort_values(by=["_sec_cnt", "_sec_clean", "_abs_dist", "Stock"], ascending=[False, True, True, True]).reset_index(drop=True)
    unique_secs = list(dict.fromkeys(work["_sec_clean"].tolist()))
    return work, {sec: PASTEL_THEMES[i % len(PASTEL_THEMES)] for i, sec in enumerate(unique_secs)}

def prep_tab(sub: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    return group_by_sector(sub)

def style_se(df: pd.DataFrame, col_colors=None, tint_map=None):
    return df if (df is None or df.empty) else df.style

def render_pulse_ring(demand_cnt: int, supply_cnt: int, active_mode: str = "DEMAND") -> str:
    is_dem = str(active_mode).upper() == "DEMAND"
    crest = BULL_SVG if is_dem else BEAR_SVG
    c1, c2 = ("#34d399", "#10b981") if is_dem else ("#fb7185", "#f43f5e")
    lbl = html.escape(f"D:{demand_cnt} · S:{supply_cnt}")
    return f'<div class="pjx-pulse-wrap"><div class="pjx-gyro"><span class="pjx-ring r1" style="border-color:{c1};"></span><span class="pjx-ring r2" style="border-color:{c2};"></span><span class="pjx-crest">{crest}</span></div><span class="pjx-pulse-txt">{lbl}</span></div>'

def render_rocket_bg(demand_cnt: int, supply_cnt: int) -> None:
    is_bull = demand_cnt >= supply_cnt
    cls = "up" if is_bull else "down"
    streaks = "".join(
        f'<span class="pjx-rkt {cls}" style="left:{6 + i * 11}%;animation-delay:{i * 0.65:.2f}s;animation-duration:{4.2 + (i % 3) * 0.9:.1f}s;"></span>'
        for i in range(9)
    )
    st.markdown(f'<div class="pjx-rkt-layer">{streaks}</div>', unsafe_allow_html=True)

def inject_3d_card_css() -> None:
    css = (
        "<style>.pjx-rkt-layer{position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:0;}"
        ".pjx-rkt{position:absolute;width:2px;height:68px;border-radius:999px;opacity:0;}"
        ".pjx-rkt.up{bottom:-80px;background:linear-gradient(to top,transparent,rgba(52,211,153,0.45),#6ee7b7);box-shadow:0 0 10px rgba(52,211,153,0.4);animation:pjxRktUp linear infinite;}"
        ".pjx-rkt.down{top:-80px;background:linear-gradient(to bottom,transparent,rgba(251,113,133,0.45),#fda4af);box-shadow:0 0 10px rgba(251,113,133,0.4);animation:pjxRktDown linear infinite;}"
        "@keyframes pjxRktUp{0%{transform:translateY(0);opacity:0;}15%{opacity:0.65;}85%{opacity:0.45;}100%{transform:translateY(-115vh);opacity:0;}}"
        "@keyframes pjxRktDown{0%{transform:translateY(0);opacity:0;}15%{opacity:0.65;}85%{opacity:0.45;}100%{transform:translateY(115vh);opacity:0;}}"
        ".pjx-pulse-wrap{display:inline-flex;align-items:center;gap:8px;padding:4px 12px;border-radius:999px;background:#0f172a;border:1px solid rgba(255,255,255,0.18);box-shadow:0 4px 14px rgba(0,0,0,0.45);}"
        ".pjx-gyro{position:relative;width:24px;height:24px;display:flex;align-items:center;justify-content:center;}.pjx-ring{position:absolute;inset:0;border-radius:50%;border:1.5px solid #34d399;}"
        ".pjx-ring.r1{animation:pjxSpinX 3.4s linear infinite;}.pjx-ring.r2{animation:pjxSpinY 2.6s linear infinite;opacity:0.7;}"
        ".pjx-crest{position:relative;z-index:2;display:flex;align-items:center;justify-content:center;}.pjx-pulse-txt{font-size:11.5px;font-weight:800;color:#f8fafc;}"
        "@keyframes pjxSpinX{0%{transform:rotateX(0deg) rotateY(25deg);}100%{transform:rotateX(360deg) rotateY(25deg);}}"
        "@keyframes pjxSpinY{0%{transform:rotateY(0deg) rotateX(25deg);}100%{transform:rotateY(360deg) rotateX(25deg);}}"
        ".pjx-card{position:relative;border-radius:14px;padding:11px 12px 10px 12px;border:1.5px solid var(--c-brd);border-left:4px solid var(--c-acc);background:linear-gradient(155deg,var(--c-bg) 0%,#101722 100%);box-shadow:0 8px 18px rgba(0,0,0,0.42),inset 0 1px 0 rgba(255,255,255,0.16);transition:transform 0.20s ease,box-shadow 0.20s ease;cursor:pointer;z-index:2;-webkit-font-smoothing:antialiased;margin-bottom:4px;}"
        ".pjx-card:hover,.pjx-card:focus-within{transform:translateY(-4px);box-shadow:0 14px 26px rgba(0,0,0,0.68),0 0 0 1px var(--c-acc);border-color:var(--c-acc);z-index:40;}"
        ".pjx-card.is-starred{box-shadow:0 0 0 1.5px #facc15,0 10px 22px rgba(250,204,21,0.22);}"
        ".pjx-card.is-checked{opacity:0.84;}"
        ".pjx-top-row{display:flex;align-items:center;justify-content:space-between;gap:5px;margin-bottom:2px;}"
        ".pjx-sym{font-size:15px;font-weight:800;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}"
        ".pjx-badges{display:flex;align-items:center;gap:4px;flex-shrink:0;}"
        ".pjx-inzone-dot{width:8px;height:8px;border-radius:50%;background:#34d399;box-shadow:0 0 10px #34d399;}"
        ".pjx-sec{font-size:11px;font-weight:700;color:var(--c-acc);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:8px;padding-bottom:5px;border-bottom:1px solid rgba(255,255,255,0.12);}"
        ".pjx-meta-row{display:flex;align-items:center;justify-content:space-between;gap:4px;flex-wrap:wrap;}"
        ".pjx-tf-pill{font-size:10.5px;font-weight:700;padding:2px 7px;border-radius:999px;background:rgba(255,255,255,0.12);color:#f8fafc;border:1px solid rgba(255,255,255,0.20);}"
        ".pjx-rtf-pill{font-size:10px;font-weight:700;padding:2px 6px;border-radius:999px;background:rgba(251,191,36,0.24);color:#fef08a;border:1px solid rgba(251,191,36,0.55);}"
        ".pjx-dist{font-size:13px;font-weight:800;color:#f8fafc;margin-left:auto;}.pjx-dist.near{color:#6ee7b7;}.pjx-dist.inzone{color:#fde047;}"
        ".pjx-hover-pop{position:absolute;left:50%;bottom:calc(100% + 8px);transform:translateX(-50%);width:198px;padding:10px 11px;border-radius:12px;background:#0a0f18;border:1.5px solid var(--c-acc);box-shadow:0 14px 32px rgba(0,0,0,0.88);opacity:0;visibility:hidden;pointer-events:none;transition:opacity 0.16s ease;z-index:99;}"
        ".pjx-card:hover .pjx-hover-pop,.pjx-card:focus-within .pjx-hover-pop{opacity:1;visibility:visible;}"
        ".pjx-card.col-first .pjx-hover-pop{left:0;transform:none;}.pjx-card.col-last .pjx-hover-pop{left:auto;right:0;transform:none;}"
        ".pjx-pop-title{font-size:11.5px;font-weight:800;color:var(--c-acc);border-bottom:1px solid rgba(255,255,255,0.15);padding-bottom:4px;margin-bottom:6px;display:flex;justify-content:space-between;}"
        ".pjx-pop-row{display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:3px;color:#cbd5e1;}.pjx-pop-row strong{color:#fff;font-weight:700;}</style>"
    )
    st.markdown(css, unsafe_allow_html=True)

def make_zone_uid(r: dict) -> str:
    sym = str(r.get("Stock", "")).strip().upper()
    d = str(r.get("_d", "1")).strip()
    tf = str(r.get("TF", "")).strip().upper()
    px = f"{float(r.get('Proximal', 0) or 0):.2f}"
    ds = f"{float(r.get('Distal', 0) or 0):.2f}"
    return f"{sym}|{d}|{tf}|{px}|{ds}"

def _build_card_html(r: dict, theme_map: dict, col_mod: int, is_star: bool, is_chk: bool) -> str:
    sec_col = "Sector (Wt%)" if "Sector (Wt%)" in r else "Sector"
    sym = html.escape(str(r.get("Stock", "")))
    sec_raw = str(r.get(sec_col, "OTHER"))
    sec_clean = _clean_sec_name(sec_raw)
    sec_wt = _extract_sec_wt(sec_raw, r)
    bg_c, brd_c, acc_c = theme_map.get(sec_clean, PASTEL_THEMES[0])
    tf_val = html.escape(str(r.get("TF", "")))
    rtf_htf = str(r.get("RTF_HTF", "") or "").strip()
    dist_val = pd.to_numeric(r.get("Dist %", 0), errors="coerce")
    if pd.isna(dist_val):
        dist_str, dist_cls = html.escape(str(r.get("Dist %", "0"))), "pjx-dist"
    else:
        dist_str = f"{dist_val:.2f}%"
        dist_cls = "pjx-dist inzone" if dist_val <= 0 else ("pjx-dist near" if dist_val <= 1.0 else "pjx-dist")
    in_zone = bool(r.get("In_Zone", False)) or (not pd.isna(dist_val) and dist_val <= 0)
    cmp_str = html.escape(str(r.get("CMP", "—")))
    prox_str = html.escape(str(r.get("Proximal", "—")))
    distal_str = html.escape(str(r.get("Distal", "—")))
    wl_str = html.escape(str(r.get("Watchlist", "")))
    pos_cls = "col-first" if col_mod == 0 else ("col-last" if col_mod == 4 else "")
    extra_cls = (" is-starred" if is_star else "") + (" is-checked" if is_chk else "")
    badges = ""
    if is_star:
        badges += '<span title="Starred">⭐</span>'
    if is_chk:
        badges += '<span title="Checked">✅</span>'
    if in_zone:
        badges += '<span class="pjx-inzone-dot" title="In Zone"></span>'
    rtf_html = f'<span class="pjx-rtf-pill">RTF: {html.escape(rtf_htf)}</span>' if rtf_htf else ""
    wl_row = f'<div class="pjx-pop-row"><span>List</span><strong>{wl_str}</strong></div>' if wl_str else ""
    return (
        f'<div class="pjx-card {pos_cls}{extra_cls}" tabindex="0" style="--c-bg:{bg_c};--c-brd:{brd_c};--c-acc:{acc_c};">'
        f'<div class="pjx-hover-pop"><div class="pjx-pop-title"><span>{sym}</span><span>Wt: {html.escape(sec_wt)}</span></div>'
        f'<div class="pjx-pop-row"><span>CMP</span><strong>{cmp_str}</strong></div>'
        f'<div class="pjx-pop-row"><span>Proximal</span><strong>{prox_str}</strong></div>'
        f'<div class="pjx-pop-row"><span>Distal</span><strong>{distal_str}</strong></div>{wl_row}</div>'
        f'<div class="pjx-top-row"><span class="pjx-sym">{sym}</span><span class="pjx-badges">{badges}</span></div>'
        f'<div class="pjx-sec">{html.escape(sec_clean)}</div>'
        f'<div class="pjx-meta-row"><span class="pjx-tf-pill">Zone: {tf_val}</span>{rtf_html}<span class="{dist_cls}">{dist_str}</span></div></div>'
    )

def render_zone_cards(df: pd.DataFrame, max_prox: float | None = None, marks: dict | None = None, on_mark=None, on_note=None, is_ignored_sec: bool = False, key_prefix: str = "act") -> None:
    inject_3d_card_css()
    if df is None or df.empty:
        st.info("No zones in this section." if is_ignored_sec else "No zones matched your active filters.")
        return
    grouped_df, theme_map = group_by_sector(df, max_prox=max_prox)
    if grouped_df.empty:
        st.info("No zones within your selected proximity range.")
        return
    marks = marks or {}
    for sec_idx, (sec_clean, sec_df) in enumerate(grouped_df.groupby("_sec_clean", sort=False)):
        rows_list = [row.to_dict() for _, row in sec_df.iterrows()]
        for start in range(0, len(rows_list), 5):
            chunk = rows_list[start:start + 5]
            cols = st.columns(5)
            for c_i in range(5):
                if c_i >= len(chunk):
                    continue
                r = chunk[c_i]
                uid = make_zone_uid(r)
                m = marks.get(uid, {})
                is_star, is_chk = bool(m.get("star", False)), bool(m.get("chk", False))
                note_txt = str(m.get("note", "") or "").strip()
                with cols[c_i]:
                    st.markdown(_build_card_html(r, theme_map, c_i, is_star, is_chk), unsafe_allow_html=True)
                    if on_mark is not None:
                        if is_ignored_sec:
                            if st.button("♻️ Restore Zone", key=f"rst_{key_prefix}_{sec_idx}_{start}_{c_i}_{uid}", use_container_width=True):
                                on_mark(uid, "restore")
                        else:
                            b1, b2, b3, b4 = st.columns(4)
                            if b1.button("⭐" if is_star else "☆", help="Favorite / Pasand", key=f"st_{key_prefix}_{sec_idx}_{start}_{c_i}_{uid}", use_container_width=True):
                                on_mark(uid, "star")
                            if b2.button("✅" if is_chk else "☑️", help="Mark Checked", key=f"ck_{key_prefix}_{sec_idx}_{start}_{c_i}_{uid}", use_container_width=True):
                                on_mark(uid, "chk")
                            note_tip = f"📝 Note: {note_txt}" if note_txt else "📝 Add Note (max 100 words)"
                            with b3.popover("📝" if note_txt else "🗒️", help=note_tip, use_container_width=True):
                                new_n = st.text_area("Zone Note (100 words)", value=note_txt, max_chars=650, height=85, key=f"nt_in_{key_prefix}_{sec_idx}_{start}_{c_i}_{uid}", label_visibility="collapsed", placeholder="Write zone note (up to 100 words)...")
                                if st.button("Save Note", key=f"nt_sv_{key_prefix}_{sec_idx}_{start}_{c_i}_{uid}", use_container_width=True):
                                    words = new_n.strip().split()
                                    trimmed = " ".join(words[:100])
                                    if on_note is not None:
                                        on_note(uid, trimmed)
                            if b4.button("🚫", help="Not Interested", key=f"ig_{key_prefix}_{sec_idx}_{start}_{c_i}_{uid}", use_container_width=True):
                                on_mark(uid, "ign")
