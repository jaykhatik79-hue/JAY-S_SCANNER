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
    ("#182628", "#2d5a5e", "#5eead4"),
    ("#1e2030", "#3d446b", "#93c5fd"),
    ("#261f2c", "#543d66", "#d8b4fe"),
    ("#1a2922", "#315c46", "#86efac"),
    ("#29231a", "#5e4c31", "#fcd34d"),
    ("#291c22", "#5e3646", "#fda4af"),
    ("#1a252e", "#335069", "#7dd3fc"),
    ("#23261b", "#4b5434", "#bef264"),
    ("#261e1b", "#594038", "#fdba74"),
    ("#1d232a", "#3c4b5c", "#cbd5e1"),
]


def tg_send(tok: str, cid: str, msg: str) -> tuple[bool, str]:
    tok = (tok or "").strip()
    cid = (cid or "").strip()
    if not tok or not cid:
        return False, "Missing Bot Token or Chat ID"
    try:
        base_url = "https://api." + "telegram.org/bot" + tok + "/sendMessage"
        payload = json.dumps({
            "chat_id": cid,
            "text": msg,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }).encode("utf-8")
        req = urllib.request.Request(
            base_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("ok"):
                return True, "Sent"
            return False, str(data.get("description", "Telegram API Error"))
    except Exception as exc:
        return False, str(exc)


def build_normal_msg(se: dict, r: dict) -> str:
    head = (se.get("tg_head") or "⚡ PRIJEX SmartEye Zone Alert").strip()
    foot = (se.get("tg_foot") or "").strip()
    fields = se.get("tg_fields") or DEF_FIELDS
    sym = html.escape(str(r.get("Stock", "")))
    d_raw = str(r.get("_d", r.get("Dir", "DEMAND"))).upper()
    icon = "🟢" if "DEMAND" in d_raw else "🔴"
    lines = [f"\x3cb>{html.escape(head)}\x3c/b>", f"{icon} \x3cb>{sym}\x3c/b>"]
    fmap = {
        "Direction (DEMAND/SUPPLY)": f"• \x3cb>Type:\x3c/b> {html.escape(d_raw)}",
        "Timeframe (TF)": f"• \x3cb>TF:\x3c/b> {html.escape(str(r.get('TF', '')))}",
        "Proximal Price": f"• \x3cb>Proximal:\x3c/b> {html.escape(str(r.get('Proximal', '')))}",
        "Distal Price": f"• \x3cb>Distal:\x3c/b> {html.escape(str(r.get('Distal', '')))}",
        "CMP (Current Price)": f"• \x3cb>CMP:\x3c/b> {html.escape(str(r.get('CMP', '')))}",
        "Distance %": f"• \x3cb>Distance:\x3c/b> {html.escape(str(r.get('Dist %', '')))}%",
        "Leg-Out %": f"• \x3cb>Leg-Out:\x3c/b> {html.escape(str(r.get('Leg-Out %', '')))}%",
        "Sector & Weightage": f"• \x3cb>Sector:\x3c/b> {html.escape(str(r.get('Sector (Wt%)', r.get('Sector', ''))))}",
        "Zone Status": f"• \x3cb>Status:\x3c/b> {html.escape(str(r.get('Status', '')))}",
        "HTF Reaction (RTF)": f"• \x3cb>HTF Support:\x3c/b> {html.escape(str(r.get('RTF_HTF', 'None')))}",
        "Watchlist Name": f"• \x3cb>Watchlist:\x3c/b> {html.escape(str(r.get('Watchlist', '')))}",
    }
    for f in fields:
        if f in fmap:
            if f == "HTF Reaction (RTF)" and not r.get("RTF_HTF"):
                continue
            lines.append(fmap[f])
    if foot:
        lines.append(f"\n\x3ci>{html.escape(foot)}\x3c/i>")
    return "\n".join(lines)
def _clean_sec_name(sec_raw: str) -> str:
    s = str(sec_raw or "OTHER").strip()
    return (s.split("(")[0].strip() if "(" in s else s) or "OTHER"


def _extract_sec_wt(sec_raw: str, row: dict) -> str:
    if row.get("Sec_Wt") not in (None, "", "None"):
        return f"{row.get('Sec_Wt')}%"
    s = str(sec_raw or "")
    return s.split("(")[-1].replace(")", "").strip() if ("(" in s and "%" in s) else "—"


def group_by_sector(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    if df is None or df.empty:
        return pd.DataFrame(), {}
    work = df.copy()
    sec_col = "Sector (Wt%)" if "Sector (Wt%)" in work.columns else "Sector"
    if sec_col not in work.columns:
        work["Sector"] = "GENERAL"
        sec_col = "Sector"
    work["_sec_clean"] = work[sec_col].apply(_clean_sec_name)
    work["_sec_cnt"] = work["_sec_clean"].map(work["_sec_clean"].value_counts().to_dict())
    work["_dist_num"] = pd.to_numeric(work.get("Dist %", 999.0), errors="coerce").fillna(999.0)
    work = work.sort_values(
        by=["_sec_cnt", "_sec_clean", "_dist_num", "Stock"],
        ascending=[False, True, True, True],
    ).reset_index(drop=True)
    unique_secs = list(dict.fromkeys(work["_sec_clean"].tolist()))
    theme_map = {sec: PASTEL_THEMES[i % len(PASTEL_THEMES)] for i, sec in enumerate(unique_secs)}
    return work, theme_map


def prep_tab(sub: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    return group_by_sector(sub)


def style_se(df: pd.DataFrame, col_colors=None, tint_map=None):
    return df if (df is None or df.empty) else df.style


def render_pulse_ring(demand_cnt: int, supply_cnt: int, active_mode: str = "DEMAND") -> str:
    is_dem = str(active_mode).upper() == "DEMAND"
    c1 = "#34d399" if is_dem else "#fb7185"
    c2 = "#38bdf8" if is_dem else "#fbbf24"
    lbl = html.escape(f"D:{demand_cnt} · S:{supply_cnt}")
    return (
        f'\x3cdiv class="pjx-pulse-wrap">\x3cdiv class="pjx-gyro">'
        f'\x3cspan class="pjx-ring r1" style="border-color:{c1};">\x3c/span>'
        f'\x3cspan class="pjx-ring r2" style="border-color:{c2};">\x3c/span>'
        f'\x3cspan class="pjx-core" style="background:{c1};box-shadow:0 0 10px {c1};">\x3c/span>'
        f'\x3c/div>\x3cspan class="pjx-pulse-txt">{lbl}\x3c/span>\x3c/div>'
    )


def inject_3d_card_css() -> None:
    css = (
        "\x3cstyle>"
        ".pjx-pulse-wrap{display:inline-flex;align-items:center;gap:8px;padding:4px 10px;border-radius:999px;background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.10);backdrop-filter:blur(8px);}"
        ".pjx-gyro{position:relative;width:20px;height:20px;perspective:120px;transform-style:preserve-3d;}"
        ".pjx-ring{position:absolute;inset:0;border-radius:50%;border:1.5px solid #34d399;}"
        ".pjx-ring.r1{animation:pjxSpinX 3.2s linear infinite;}"
        ".pjx-ring.r2{animation:pjxSpinY 2.4s linear infinite;opacity:0.75;}"
        ".pjx-core{position:absolute;top:7px;left:7px;width:6px;height:6px;border-radius:50%;}"
        ".pjx-pulse-txt{font-size:11px;font-weight:600;color:#cbd5e1;}"
        "@keyframes pjxSpinX{0%{transform:rotateX(0deg) rotateY(25deg);}100%{transform:rotateX(360deg) rotateY(25deg);}}"
        "@keyframes pjxSpinY{0%{transform:rotateY(0deg) rotateX(25deg);}100%{transform:rotateY(360deg) rotateX(25deg);}}"
        ".pjx-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;margin:10px 0 24px 0;perspective:1100px;}"
        "@media (max-width:1100px){.pjx-grid{grid-template-columns:repeat(3,minmax(0,1fr));}}"
        "@media (max-width:680px){.pjx-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;}}"
        ".pjx-card{position:relative;border-radius:14px;padding:12px 12px 11px 12px;border:1px solid var(--c-brd);background:linear-gradient(145deg,var(--c-bg),rgba(15,20,28,0.92));box-shadow:0 6px 16px rgba(0,0,0,0.32);transform-style:preserve-3d;transition:transform 0.24s ease,box-shadow 0.24s ease,border-color 0.24s ease;cursor:pointer;z-index:1;}"
        ".pjx-card:hover,.pjx-card:focus-within{transform:translateY(-5px) rotateX(4deg) rotateY(-3deg) scale(1.02);box-shadow:0 14px 26px rgba(0,0,0,0.50);border-color:var(--c-acc);z-index:30;}"
        ".pjx-top-row{display:flex;align-items:center;justify-content:space-between;gap:4px;margin-bottom:4px;}"
        ".pjx-sym{font-size:14.5px;font-weight:800;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}"
        ".pjx-inzone-dot{width:7px;height:7px;border-radius:50%;background:#34d399;box-shadow:0 0 8px #34d399;flex-shrink:0;}"
        ".pjx-sec{font-size:11px;font-weight:600;color:var(--c-acc);opacity:0.92;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:8px;}"
        ".pjx-meta-row{display:flex;align-items:center;justify-content:space-between;gap:4px;flex-wrap:wrap;}"
        ".pjx-tf-pill{font-size:11px;font-weight:700;padding:2px 7px;border-radius:6px;background:rgba(255,255,255,0.08);color:#e2e8f0;border:1px solid rgba(255,255,255,0.12);}"
        ".pjx-rtf-pill{font-size:10px;font-weight:700;padding:2px 6px;border-radius:6px;background:rgba(251,191,36,0.16);color:#fde68a;border:1px solid rgba(251,191,36,0.38);}"
        ".pjx-dist{font-size:12.5px;font-weight:800;color:#e2e8f0;margin-left:auto;}"
        ".pjx-dist.near{color:#6ee7b7;}.pjx-dist.inzone{color:#fde047;}"
        ".pjx-hover-pop{position:absolute;left:50%;bottom:calc(100% + 8px);transform:translateX(-50%) translateY(6px) scale(0.95);width:196px;padding:10px 11px;border-radius:12px;background:rgba(13,18,26,0.97);border:1px solid var(--c-acc);box-shadow:0 12px 28px rgba(0,0,0,0.65);backdrop-filter:blur(12px);opacity:0;visibility:hidden;pointer-events:none;transition:all 0.20s ease;z-index:99;}"
        ".pjx-card:hover .pjx-hover-pop,.pjx-card:focus-within .pjx-hover-pop{opacity:1;visibility:visible;transform:translateX(-50%) translateY(0px) scale(1);}"
        ".pjx-card.col-first .pjx-hover-pop{left:0;transform:translateX(0) translateY(6px) scale(0.95);}"
        ".pjx-card.col-first:hover .pjx-hover-pop{transform:translateX(0) translateY(0) scale(1);}"
        ".pjx-card.col-last .pjx-hover-pop{left:auto;right:0;transform:translateX(0) translateY(6px) scale(0.95);}"
        ".pjx-card.col-last:hover .pjx-hover-pop{transform:translateX(0) translateY(0) scale(1);}"
        ".pjx-pop-title{font-size:11px;font-weight:800;color:var(--c-acc);border-bottom:1px solid rgba(255,255,255,0.10);padding-bottom:4px;margin-bottom:6px;display:flex;justify-content:space-between;}"
        ".pjx-pop-row{display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:3px;color:#cbd5e1;}"
        ".pjx-pop-row strong{color:#f8fafc;font-weight:700;}"
        "\x3c/style>"
    )
    st.markdown(css, unsafe_allow_html=True)


def render_zone_cards(df: pd.DataFrame) -> None:
    inject_3d_card_css()
    if df is None or df.empty:
        st.info("No zones matched your active filters.")
        return
    grouped_df, theme_map = group_by_sector(df)
    sec_col = "Sector (Wt%)" if "Sector (Wt%)" in grouped_df.columns else "Sector"
    cards_html = ['\x3cdiv class="pjx-grid">']
    for idx, row in grouped_df.iterrows():
        r = row.to_dict()
        sym = html.escape(str(r.get("Stock", "")))
        sec_raw = str(r.get(sec_col, "OTHER"))
        sec_clean = _clean_sec_name(sec_raw)
        sec_wt = _extract_sec_wt(sec_raw, r)
        bg_c, brd_c, acc_c = theme_map.get(sec_clean, PASTEL_THEMES[0])
        tf_val = html.escape(str(r.get("TF", "")))
        rtf_htf = str(r.get("RTF_HTF", "") or "").strip()
        dist_val = pd.to_numeric(r.get("Dist %", 0), errors="coerce")
        if pd.isna(dist_val):
            dist_str = html.escape(str(r.get("Dist %", "0")))
            dist_cls = "pjx-dist"
        else:
            dist_str = f"{dist_val:.2f}%"
            dist_cls = "pjx-dist inzone" if dist_val <= 0 else ("pjx-dist near" if dist_val <= 1.0 else "pjx-dist")
        in_zone = bool(r.get("In_Zone", False)) or (not pd.isna(dist_val) and dist_val <= 0)
        cmp_str = html.escape(str(r.get("CMP", "—")))
        prox_str = html.escape(str(r.get("Proximal", "—")))
        distal_str = html.escape(str(r.get("Distal", "—")))
        wl_str = html.escape(str(r.get("Watchlist", "")))
        col_mod = idx % 5
        pos_cls = "col-first" if col_mod == 0 else ("col-last" if col_mod == 4 else "")
        dot_html = '\x3cspan class="pjx-inzone-dot" title="In Zone">\x3c/span>' if in_zone else ""
        rtf_html = f'\x3cspan class="pjx-rtf-pill">RTF: {html.escape(rtf_htf)}\x3c/span>' if rtf_htf else ""
        wl_row = f'\x3cdiv class="pjx-pop-row">\x3cspan>List\x3c/span>\x3cstrong>{wl_str}\x3c/strong>\x3c/div>' if wl_str else ""
        cards_html.append(
            f'\x3cdiv class="pjx-card {pos_cls}" tabindex="0" style="--c-bg:{bg_c};--c-brd:{brd_c};--c-acc:{acc_c};">'
            f'\x3cdiv class="pjx-hover-pop">'
            f'\x3cdiv class="pjx-pop-title">\x3cspan>{sym}\x3c/span>\x3cspan>Wt: {html.escape(sec_wt)}\x3c/span>\x3c/div>'
            f'\x3cdiv class="pjx-pop-row">\x3cspan>CMP\x3c/span>\x3cstrong>{cmp_str}\x3c/strong>\x3c/div>'
            f'\x3cdiv class="pjx-pop-row">\x3cspan>Proximal\x3c/span>\x3cstrong>{prox_str}\x3c/strong>\x3c/div>'
            f'\x3cdiv class="pjx-pop-row">\x3cspan>Distal\x3c/span>\x3cstrong>{distal_str}\x3c/strong>\x3c/div>'
            f'{wl_row}\x3c/div>'
            f'\x3cdiv class="pjx-top-row">\x3cspan class="pjx-sym">{sym}\x3c/span>{dot_html}\x3c/div>'
            f'\x3cdiv class="pjx-sec">{html.escape(sec_clean)}\x3c/div>'
            f'\x3cdiv class="pjx-meta-row">\x3cspan class="pjx-tf-pill">Zone: {tf_val}\x3c/span>{rtf_html}\x3cspan class="{dist_cls}">{dist_str}\x3c/span>\x3c/div>'
            f'\x3c/div>'
        )
    cards_html.append("\x3c/div>")
    st.markdown("".join(cards_html), unsafe_allow_html=True)
