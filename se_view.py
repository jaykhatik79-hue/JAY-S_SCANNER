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
    c1, c2 = ("#34d399", "#38bdf8") if is_dem else ("#fb7185", "#fbbf24")
    lbl = html.escape(f"D:{demand_cnt} · S:{supply_cnt}")
    return f'\x3cdiv class="pjx-pulse-wrap">\x3cdiv class="pjx-gyro">\x3cspan class="pjx-ring r1" style="border-color:{c1};">\x3c/span>\x3cspan class="pjx-ring r2" style="border-color:{c2};">\x3c/span>\x3cspan class="pjx-core" style="background:{c1};box-shadow:0 0 10px {c1};">\x3c/span>\x3c/div>\x3cspan class="pjx-pulse-txt">{lbl}\x3c/span>\x3c/div>'

def inject_3d_card_css() -> None:
    css = (
        "\x3cstyle>.pjx-pulse-wrap{display:inline-flex;align-items:center;gap:8px;padding:5px 12px;border-radius:999px;background:#0f172a;border:1px solid rgba(255,255,255,0.16);box-shadow:0 4px 12px rgba(0,0,0,0.4);}"
        ".pjx-gyro{position:relative;width:20px;height:20px;}.pjx-ring{position:absolute;inset:0;border-radius:50%;border:1.5px solid #34d399;}"
        ".pjx-ring.r1{animation:pjxSpinX 3.2s linear infinite;}.pjx-ring.r2{animation:pjxSpinY 2.4s linear infinite;opacity:0.75;}"
        ".pjx-core{position:absolute;top:7px;left:7px;width:6px;height:6px;border-radius:50%;}.pjx-pulse-txt{font-size:11.5px;font-weight:700;color:#f1f5f9;}"
        "@keyframes pjxSpinX{0%{transform:rotateX(0deg) rotateY(25deg);}100%{transform:rotateX(360deg) rotateY(25deg);}}"
        "@keyframes pjxSpinY{0%{transform:rotateY(0deg) rotateX(25deg);}100%{transform:rotateY(360deg) rotateX(25deg);}}"
        ".pjx-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:13px;margin:10px 0 14px 0;}"
        "@media (max-width:1100px){.pjx-grid{grid-template-columns:repeat(3,minmax(0,1fr));}}"
        "@media (max-width:680px){.pjx-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;}}"
        ".pjx-card{position:relative;border-radius:14px;padding:12px 13px 11px 13px;border:1.5px solid var(--c-brd);border-left:4px solid var(--c-acc);background:linear-gradient(155deg,var(--c-bg) 0%,#101722 100%);box-shadow:0 8px 18px rgba(0,0,0,0.42),inset 0 1px 0 rgba(255,255,255,0.16);transition:transform 0.20s ease,box-shadow 0.20s ease;cursor:pointer;z-index:1;-webkit-font-smoothing:antialiased;}"
        ".pjx-card:hover,.pjx-card:focus-within{transform:translateY(-5px);box-shadow:0 16px 30px rgba(0,0,0,0.68),0 0 0 1px var(--c-acc);border-color:var(--c-acc);z-index:40;}"
        ".pjx-top-row{display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:3px;}"
        ".pjx-sym{font-size:15.5px;font-weight:800;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}"
        ".pjx-inzone-dot{width:8px;height:8px;border-radius:50%;background:#34d399;box-shadow:0 0 10px #34d399;flex-shrink:0;}"
        ".pjx-sec{font-size:11.5px;font-weight:700;color:var(--c-acc);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:9px;padding-bottom:6px;border-bottom:1px solid rgba(255,255,255,0.12);}"
        ".pjx-meta-row{display:flex;align-items:center;justify-content:space-between;gap:5px;flex-wrap:wrap;}"
        ".pjx-tf-pill{font-size:11px;font-weight:700;padding:2.5px 8px;border-radius:999px;background:rgba(255,255,255,0.12);color:#f8fafc;border:1px solid rgba(255,255,255,0.20);}"
        ".pjx-rtf-pill{font-size:10.5px;font-weight:700;padding:2.5px 7px;border-radius:999px;background:rgba(251,191,36,0.24);color:#fef08a;border:1px solid rgba(251,191,36,0.55);}"
        ".pjx-dist{font-size:13.5px;font-weight:800;color:#f8fafc;margin-left:auto;}.pjx-dist.near{color:#6ee7b7;}.pjx-dist.inzone{color:#fde047;}"
        ".pjx-hover-pop{position:absolute;left:50%;bottom:calc(100% + 10px);transform:translateX(-50%);width:204px;padding:11px 12px;border-radius:13px;background:#0a0f18;border:1.5px solid var(--c-acc);box-shadow:0 14px 32px rgba(0,0,0,0.88);opacity:0;visibility:hidden;pointer-events:none;transition:opacity 0.16s ease;z-index:99;}"
        ".pjx-card:hover .pjx-hover-pop,.pjx-card:focus-within .pjx-hover-pop{opacity:1;visibility:visible;}"
        ".pjx-card.col-first .pjx-hover-pop{left:0;transform:none;}.pjx-card.col-last .pjx-hover-pop{left:auto;right:0;transform:none;}"
        ".pjx-pop-title{font-size:12px;font-weight:800;color:var(--c-acc);border-bottom:1px solid rgba(255,255,255,0.15);padding-bottom:5px;margin-bottom:7px;display:flex;justify-content:space-between;}"
        ".pjx-pop-row{display:flex;justify-content:space-between;font-size:12px;margin-bottom:4px;color:#cbd5e1;}.pjx-pop-row strong{color:#fff;font-weight:700;}\x3c/style>"
    )
    st.markdown(css, unsafe_allow_html=True)

def render_zone_cards(df: pd.DataFrame, max_prox: float | None = None) -> None:
    inject_3d_card_css()
    if df is None or df.empty:
        st.info("No zones matched your active filters.")
        return
    grouped_df, theme_map = group_by_sector(df, max_prox=max_prox)
    if grouped_df.empty:
        st.info("No zones within your selected proximity range.")
        return
    sec_col = "Sector (Wt%)" if "Sector (Wt%)" in grouped_df.columns else "Sector"
    blocks_html = []
    for sec_clean, sec_df in grouped_df.groupby("_sec_clean", sort=False):
        bg_c, brd_c, acc_c = theme_map.get(sec_clean, PASTEL_THEMES[0])
        sec_cards = ['\x3cdiv class="pjx-grid">']
        for local_idx, (_, row) in enumerate(sec_df.iterrows()):
            r = row.to_dict()
            sym, sec_raw = html.escape(str(r.get("Stock", ""))), str(r.get(sec_col, "OTHER"))
            sec_wt, tf_val = _extract_sec_wt(sec_raw, r), html.escape(str(r.get("TF", "")))
            rtf_htf = str(r.get("RTF_HTF", "") or "").strip()
            dist_val = pd.to_numeric(r.get("Dist %", 0), errors="coerce")
            if pd.isna(dist_val):
                dist_str, dist_cls = html.escape(str(r.get("Dist %", "0"))), "pjx-dist"
            else:
                dist_str = f"{dist_val:.2f}%"
                dist_cls = "pjx-dist inzone" if dist_val <= 0 else ("pjx-dist near" if dist_val <= 1.0 else "pjx-dist")
            in_zone = bool(r.get("In_Zone", False)) or (not pd.isna(dist_val) and dist_val <= 0)
            cmp_str, prox_str, distal_str = html.escape(str(r.get("CMP", "—"))), html.escape(str(r.get("Proximal", "—"))), html.escape(str(r.get("Distal", "—")))
            wl_str = html.escape(str(r.get("Watchlist", "")))
            col_mod = local_idx % 5
            pos_cls = "col-first" if col_mod == 0 else ("col-last" if col_mod == 4 else "")
            dot_html = '\x3cspan class="pjx-inzone-dot" title="In Zone">\x3c/span>' if in_zone else ""
            rtf_html = f'\x3cspan class="pjx-rtf-pill">RTF: {html.escape(rtf_htf)}\x3c/span>' if rtf_htf else ""
            wl_row = f'\x3cdiv class="pjx-pop-row">\x3cspan>List\x3c/span>\x3cstrong>{wl_str}\x3c/strong>\x3c/div>' if wl_str else ""
            sec_cards.append(
                f'\x3cdiv class="pjx-card {pos_cls}" tabindex="0" style="--c-bg:{bg_c};--c-brd:{brd_c};--c-acc:{acc_c};">'
                f'\x3cdiv class="pjx-hover-pop"><div class="pjx-pop-title">\x3cspan>{sym}\x3c/span>\x3cspan>Wt: {html.escape(sec_wt)}\x3c/span>\x3c/div>'
                f'\x3cdiv class="pjx-pop-row">\x3cspan>CMP\x3c/span>\x3cstrong>{cmp_str}\x3c/strong>\x3c/div>'
                f'\x3cdiv class="pjx-pop-row">\x3cspan>Proximal\x3c/span>\x3cstrong>{prox_str}\x3c/strong>\x3c/div>'
                f'\x3cdiv class="pjx-pop-row">\x3cspan>Distal\x3c/span>\x3cstrong>{distal_str}\x3c/strong>\x3c/div>{wl_row}\x3c/div>'
                f'\x3cdiv class="pjx-top-row">\x3cspan class="pjx-sym">{sym}\x3c/span>{dot_html}\x3c/div>'
                f'\x3cdiv class="pjx-sec">{html.escape(sec_clean)}\x3c/div>'
                f'\x3cdiv class="pjx-meta-row">\x3cspan class="pjx-tf-pill">Zone: {tf_val}\x3c/span>{rtf_html}\x3cspan class="{dist_cls}">{dist_str}\x3c/span>\x3c/div>\x3c/div>'
            )
        sec_cards.append("\x3c/div>")
        blocks_html.append("".join(sec_cards))
    st.markdown("".join(blocks_html), unsafe_allow_html=True)

