import streamlit as st
import pandas as pd
import urllib.request, urllib.parse, json, re, html

@st.cache_data(ttl=86400, show_spinner=False)
def _resolve_kundali_symbol(raw_query: str, dl) -> tuple[str | None, str]:
    tok = re.sub(r"\s+", " ", str(raw_query or "").strip())
    if not tok:
        return None, ""
    up = tok.upper().replace(".NS", "").replace(".BO", "")
    known = set(getattr(dl, "ALL_SEC_MAP", {}).keys()) | set(getattr(dl, "ALL_IDX_NAMES", [])) | set(getattr(dl, "STK_WT", {}).keys())
    if up in known:
        return up, up
    if re.fullmatch(r"[A-Z0-9&-]{2,18}", up) and " " not in tok:
        try:
            chk = dl.get_hist((dl.to_yf_ticker(up),))
            if chk and dl.to_yf_ticker(up) in chk and not chk[dl.to_yf_ticker(up)].empty:
                return up, up
        except Exception:
            pass
    try:
        q = urllib.parse.quote(tok)
        url = f"https://yahoo.com{q}&quotesCount=6&newsCount=0"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for item in data.get("quotes", []):
            sym_yf = str(item.get("symbol", "")).upper()
            exch = str(item.get("exchange", "")).upper()
            disp_nm = str(item.get("shortname") or item.get("longname") or "").strip()
            if sym_yf.endswith(".NS") or exch in ("NSI", "NSE"):
                clean = sym_yf.replace(".NS", "").strip()
                if clean:
                    return clean, (disp_nm or clean)
    except Exception:
        pass
    return None, tok

def _calc_back_moves(df: pd.DataFrame) -> dict:
    if df is None or df.empty or len(df) < 2:
        return {"cmp": 0.0, "d3": 0.0, "w2": 0.0, "m2": 0.0}
    idx = pd.to_datetime(df.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    df_c = df.copy()
    df_c.index = idx
    cmp = float(df_c["Close"].iloc[-1])

    def _pct_from(base_val: float) -> float:
        return round(((cmp - base_val) / base_val) * 100.0, 2) if base_val > 0 else 0.0

    # 3D Back Move % (पिछले 3 ट्रेडिंग दिनों की कुल चाल)
    d3_base = float(df_c["Close"].iloc[-4]) if len(df_c) >= 4 else float(df_c["Close"].iloc[0])

    # 2W Back Move % (पिछले 2 हफ्तों की कुल चाल)
    wk_grp = (idx - pd.to_timedelta(idx.weekday, unit="D")).normalize()
    df_w = df_c.groupby(wk_grp, sort=True)["Close"].last()
    w2_base = float(df_w.iloc[-3]) if len(df_w) >= 3 else float(df_w.iloc[0])

    # 2M Back Move % (पिछले 2 महीनों की कुल चाल)
    m_grp = idx.year * 12 + (idx.month - 1)
    df_m = df_c.groupby(m_grp, sort=True)["Close"].last()
    m2_base = float(df_m.iloc[-3]) if len(df_m) >= 3 else float(df_m.iloc[0])

    return {
        "cmp": round(cmp, 2),
        "d3": _pct_from(d3_base),
        "w2": _pct_from(w2_base),
        "m2": _pct_from(m2_base),
    }

def _fmt_pct_badge(val: float) -> tuple[str, str, str]:
    if val > 0:
        return f"+{val:.2f}%", "#4ade80", "rgba(34, 197, 94, 0.14)"
    if val < 0:
        return f"{val:.2f}%", "#f87171", "rgba(239, 68, 68, 0.14)"
    return "0.00%", "#94a3b8", "rgba(148, 163, 184, 0.12)"
def render_kundali(dl, uch: str = ""):
    st.markdown(
        """
        <style>
        .pjx-nb-sheet {
            background: radial-gradient(circle at top left, #111c33 0%, #090e1a 100%);
            background-image:
                linear-gradient(rgba(56, 189, 248, 0.05) 1px, transparent 1px),
                linear-gradient(90deg, rgba(56, 189, 248, 0.05) 1px, transparent 1px);
            background-size: 22px 22px;
            border: 1.5px solid rgba(56, 189, 248, 0.28);
            border-radius: 18px;
            padding: 20px 18px;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
            margin-top: 8px;
        }
        .pjx-nb-center {
            max-width: 440px;
            margin: 0 auto 14px auto;
            background: linear-gradient(145deg, #0f172a 0%, #1e293b 100%);
            border: 2px solid #38bdf8;
            border-radius: 16px;
            padding: 14px 18px;
            text-align: center;
            box-shadow: 0 0 24px rgba(56, 189, 248, 0.22);
        }
        .pjx-nb-stk {
            font-size: 21px;
            font-weight: 900;
            color: #f8fafc;
            letter-spacing: 0.6px;
        }
        .pjx-nb-cmp {
            display: inline-block;
            margin-top: 4px;
            font-size: 13px;
            font-weight: 800;
            color: #fde047;
            background: rgba(250, 204, 21, 0.12);
            border: 1px solid rgba(250, 204, 21, 0.35);
            padding: 2px 10px;
            border-radius: 999px;
        }
        .pjx-nb-sec-pill {
            margin-top: 8px;
            font-size: 12.5px;
            font-weight: 800;
            color: #7dd3fc;
            background: rgba(56, 189, 248, 0.14);
            border: 1px dashed rgba(56, 189, 248, 0.45);
            padding: 5px 12px;
            border-radius: 10px;
            display: inline-block;
        }
        .pjx-nb-tree-line {
            display: flex;
            justify-content: center;
            align-items: center;
            margin: 0 auto 12px auto;
            max-width: 560px;
        }
        .pjx-nb-branch-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 16px;
            max-width: 820px;
            margin: 0 auto;
        }
        @media (max-width: 768px) {
            .pjx-nb-branch-grid { grid-template-columns: 1fr; }
        }
        .pjx-nb-box {
            background: rgba(15, 23, 42, 0.90);
            border: 1.5px solid rgba(148, 163, 184, 0.28);
            border-radius: 14px;
            padding: 14px 15px;
            position: relative;
        }
        .pjx-nb-box-title {
            font-size: 13px;
            font-weight: 800;
            letter-spacing: 0.4px;
            margin-bottom: 10px;
            padding-bottom: 6px;
            border-bottom: 1px dashed rgba(148, 163, 184, 0.25);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .pjx-nb-node {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 8px 11px;
            margin-bottom: 8px;
            border-radius: 10px;
            border-left: 3.5px solid #38bdf8;
            background: rgba(30, 41, 59, 0.65);
            font-size: 13px;
            font-weight: 700;
            color: #e2e8f0;
        }
        .pjx-nb-node:last-child { margin-bottom: 0; }
        .pjx-nb-val {
            font-size: 13.5px;
            font-weight: 900;
            padding: 2px 9px;
            border-radius: 7px;
        }
        .pjx-nb-future {
            max-width: 820px;
            margin: 14px auto 0 auto;
            border: 1px dashed rgba(148, 163, 184, 0.30);
            border-radius: 12px;
            padding: 9px 14px;
            text-align: center;
            font-size: 11.5px;
            color: #94a3b8;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns([3.8, 1.2])
    raw_q = c1.text_input(
        "🔍 Stock Name या NSE Symbol डालें:",
        placeholder="उदाहरण: RELIANCE, Tata Motors, HDFC Bank, INFY...",
        label_visibility="collapsed",
        key=f"knd_inp_{uch}",
    )
    c2.button("📜 कुंडली देखें", use_container_width=True, type="primary", key=f"knd_btn_{uch}")

    if not str(raw_q or "").strip():
        st.info("ऊपर किसी भी स्टॉक का **नाम (जैसे Tata Motors)** या **NSE Symbol (जैसे RELIANCE)** डालें—उसकी पूरी कुंडली नोटबुक डायग्राम में खुल जाएगी।")
        return

    sym, disp_name = _resolve_kundali_symbol(raw_q, dl)
    if not sym:
        st.error(f"❌ '{raw_q}' नाम या सिंबल का कोई NSE स्टॉक नहीं मिला।")
        return

    stk_tk = dl.to_yf_ticker(sym)
    auto_secs = dl.get_auto_sectors((stk_tk,)) if hasattr(dl, "get_auto_sectors") else {}
    raw_sec = sym if sym in getattr(dl, "ALL_IDX_NAMES", []) else auto_secs.get(sym, getattr(dl, "ALL_SEC_MAP", {}).get(sym, "NIFTY 500"))
    api_sec = "NIFTY FIN SERVICE" if raw_sec in ("NIFTY PVT FIN", "NIFTY PSU FIN") else raw_sec

    lwts = dl.get_live_sector_weights((api_sec,)) if (hasattr(dl, "get_live_sector_weights") and api_sec in getattr(dl, "ALL_IDX_NAMES", [])) else {}
    wt = 100.0 if sym in getattr(dl, "ALL_IDX_NAMES", []) else float(lwts.get((api_sec, sym), getattr(dl, "STK_WT", {}).get(sym, 0.0)))

    fetch_tks = [stk_tk]
    sec_tk = dl.to_yf_ticker(api_sec) if api_sec in getattr(dl, "ALL_IDX_NAMES", []) else ""
    if sec_tk and sec_tk != stk_tk:
        fetch_tks.append(sec_tk)

    dmap = dl.get_hist(tuple(fetch_tks))
    df_stk = dmap.get(stk_tk)
    if df_stk is None or df_stk.empty:
        st.warning(f"⚠️ {sym} का डेटा अभी उपलब्ध नहीं है।")
        return

    stk_mv = _calc_back_moves(df_stk)
    df_sec = dmap.get(sec_tk) if sec_tk else None
    sec_mv = _calc_back_moves(df_sec) if (df_sec is not None and not df_sec.empty) else {"cmp": 0.0, "d3": 0.0, "w2": 0.0, "m2": 0.0}

    s_d3_t, s_d3_c, s_d3_bg = _fmt_pct_badge(stk_mv["d3"])
    s_w2_t, s_w2_c, s_w2_bg = _fmt_pct_badge(stk_mv["w2"])
    s_m2_t, s_m2_c, s_m2_bg = _fmt_pct_badge(stk_mv["m2"])

    i_d3_t, i_d3_c, i_d3_bg = _fmt_pct_badge(sec_mv["d3"])
    i_w2_t, i_w2_c, i_w2_bg = _fmt_pct_badge(sec_mv["w2"])
    i_m2_t, i_m2_c, i_m2_bg = _fmt_pct_badge(sec_mv["m2"])

    wt_lbl = f" • Weightage: {wt:.2f}%" if wt > 0 else ""
    sec_disp = f"{raw_sec}{wt_lbl}"
    sub_title = f" ({disp_name})" if disp_name and disp_name.upper() != sym else ""

    diagram_html = f"""
    <div class="pjx-nb-sheet">
        <div class="pjx-nb-center">
            <div class="pjx-nb-stk">📌 {html.escape(sym)}<span style="font-size:13px;color:#94a3b8;font-weight:600;">{html.escape(sub_title)}</span></div>
            <div class="pjx-nb-cmp">CMP: ₹{stk_mv['cmp']}</div><br/>
            <div class="pjx-nb-sec-pill">🏭 {html.escape(sec_disp)}</div>
        </div>
        <div class="pjx-nb-tree-line">
            <svg width="100%" height="34" viewBox="0 0 560 34" fill="none">
                <path d="M280 0 V16 H135 V34" stroke="#38bdf8" stroke-width="2" stroke-dasharray="4 3"/>
                <path d="M280 16 H425 V34" stroke="#a78bfa" stroke-width="2" stroke-dasharray="4 3"/>
                <circle cx="280" cy="16" r="4" fill="#fde047"/>
                <polygon points="135,34 130,26 140,26" fill="#38bdf8"/>
                <polygon points="425,34 420,26 430,26" fill="#a78bfa"/>
            </svg>
        </div>
        <div class="pjx-nb-branch-grid">
            <div class="pjx-nb-box" style="border-color:rgba(56,189,248,0.45);">
                <div class="pjx-nb-box-title" style="color:#38bdf8;">
                    <span>📈 {html.escape(sym)} (Stock Back Move)</span>
                    <span style="font-size:11px;color:#94a3b8;">Notes #1</span>
                </div>
                <div class="pjx-nb-node" style="border-left-color:{s_d3_c};">
                    <span>↳ 3 Days Back Move</span>
                    <span class="pjx-nb-val" style="color:{s_d3_c};background:{s_d3_bg};">{s_d3_t}</span>
                </div>
                <div class="pjx-nb-node" style="border-left-color:{s_w2_c};">
                    <span>↳ 2 Weeks Back Move</span>
                    <span class="pjx-nb-val" style="color:{s_w2_c};background:{s_w2_bg};">{s_w2_t}</span>
                </div>
                <div class="pjx-nb-node" style="border-left-color:{s_m2_c};">
                    <span>↳ 2 Months Back Move</span>
                    <span class="pjx-nb-val" style="color:{s_m2_c};background:{s_m2_bg};">{s_m2_t}</span>
                </div>
            </div>
            <div class="pjx-nb-box" style="border-color:rgba(167,139,250,0.45);">
                <div class="pjx-nb-box-title" style="color:#c084fc;">
                    <span>🏭 {html.escape(raw_sec)} (Sector Move)</span>
                    <span style="font-size:11px;color:#94a3b8;">Notes #2</span>
                </div>
                <div class="pjx-nb-node" style="border-left-color:{i_d3_c};">
                    <span>↳ Sector 3 Days Back</span>
                    <span class="pjx-nb-val" style="color:{i_d3_c};background:{i_d3_bg};">{i_d3_t}</span>
                </div>
                <div class="pjx-nb-node" style="border-left-color:{i_w2_c};">
                    <span>↳ Sector 2 Weeks Back</span>
                    <span class="pjx-nb-val" style="color:{i_w2_c};background:{i_w2_bg};">{i_w2_t}</span>
                </div>
                <div class="pjx-nb-node" style="border-left-color:{i_m2_c};">
                    <span>↳ Sector 2 Months Back</span>
                    <span class="pjx-nb-val" style="color:{i_m2_c};background:{i_m2_bg};">{i_m2_t}</span>
                </div>
            </div>
        </div>
        <div class="pjx-nb-future">
