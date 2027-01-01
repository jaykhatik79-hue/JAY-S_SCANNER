import streamlit as st, json, base64, os, re, time, threading, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from se_view import tg_send, ALL_FIELDS, DEF_FIELDS, build_normal_msg
from se_engine import TFS, get_shared_codes, parse_pine, scan_pine
from smile_popups import check_and_trigger_smile_popup
from nav_router import render_main_router
import data_loader as dl

st.set_page_config(page_title="PRIJEX | A Stock Market Scanner", page_icon="⚡", layout="wide", initial_sidebar_state="expanded")
_logo_f = next((f for f in ["IMG_20261219_212427.jpg", "logo.png", "logo.jpg"] if os.path.exists(f)), "")
_bg_b64 = base64.b64encode(open(_logo_f, "rb").read()).decode() if _logo_f else ""
_bg_css = (
    f'[data-testid="stAppViewContainer"]::before{{content:"";position:fixed;top:50%;left:50%;'
    f'transform:translate(-50%,-50%);width:320px;height:320px;'
    f'background:url("data:image/jpeg;base64,{_bg_b64}") no-repeat center center/contain;'
    f'opacity:0.11;mix-blend-mode:screen;border-radius:24px;pointer-events:none;z-index:0;'
    f'animation:pjxLogoFloat 7s ease-in-out infinite;}}'
    if _bg_b64 else ""
)
st.markdown(
    f"<style>#MainMenu,footer,.stDeployButton,[data-testid=\"stAppDeployButton\"],[data-testid=\"stStatusWidget\"]{{display:none!important;}}"
    f"header[data-testid=\"stHeader\"]{{background:transparent!important;}}"
    f"@keyframes pjxLogoFloat{{0%,100%{{transform:translate(-50%,-50%) scale(1);opacity:0.10;}}50%{{transform:translate(-50%,-52%) scale(1.04);opacity:0.15;}}}}"
    f"{_bg_css}"
    f"[data-testid=\"stSidebarUserContent\"]{{max-height:85dvh!important;overflow-y:scroll!important;-webkit-overflow-scrolling:touch!important;padding-bottom:360px!important;}}"
    f".block-container{{padding-top:2.8rem!important;padding-bottom:4.5rem!important;position:relative;z-index:1;}}"
    f".hero-box{{background:linear-gradient(135deg,#090d16 0%,#111c33 55%,#0a3d3f 100%);border:1px solid rgba(56,189,248,0.3);padding:14px 18px;border-radius:12px;margin-bottom:12px;color:#fff;display:flex;flex-direction:column;justify-content:center;box-shadow:0 8px 24px rgba(0,0,0,0.35);}}"
    f".hero-title{{font-weight:800;font-size:17px;line-height:1.35;color:#f8fafc;letter-spacing:0.4px;}}"
    f".hero-sub{{margin-top:3px;color:#94a3b8;font-size:11.5px;line-height:1.3;}}"
    f"div[data-testid=\"stRadio\"]{{position:fixed;bottom:10px;left:50%;transform:translateX(-50%);z-index:999;background:rgba(15,23,42,0.92);backdrop-filter:blur(14px);padding:5px 16px;border-radius:999px;border:1px solid rgba(56,189,248,0.40);box-shadow:0 10px 28px rgba(0,0,0,0.6),inset 0 1px 0 rgba(255,255,255,0.12);width:max-content!important;}}"
    f"div[data-testid=\"stRadio\"]>div{{flex-wrap:nowrap!important;gap:10px!important;}}"
    f"div[data-testid=\"stRadio\"] label{{margin:0!important;padding:3px 10px!important;border-radius:999px;transition:transform 0.2s ease;}}"
    f"div[data-testid=\"stRadio\"] label:hover{{transform:translateY(-2px) scale(1.06);}}"
    f"div[data-testid=\"stRadio\"] label p{{font-size:19px!important;margin:0!important;}}</style>"
    f"<div class=\"hero-box\"><div class=\"hero-title\">⚡ PRIJEX — A STOCK MARKET SCANNER</div>"
    f"<div class=\"hero-sub\">Multi-TF Price Action • Sector Mind-Map • SmartEye • Stock Kundali</div></div>",
    unsafe_allow_html=True,
)
@st.cache_data(ttl=86400, show_spinner=False)
def _validate_symbols_batch(syms_tuple: tuple) -> dict:
    res = {}
    if not syms_tuple:
        return res
    known = set(getattr(dl, "ALL_NIFTY_500", [])) | set(getattr(dl, "ALL_IDX_NAMES", [])) | set(getattr(dl, "ALL_SEC_MAP", {}).keys())
    to_check = []
    for s in syms_tuple:
        up = str(s).strip().upper()
        if not up:
            continue
        if up in known:
            res[up] = True
        else:
            to_check.append(up)
    if to_check:
        try:
            tks = tuple(dl.to_yf_ticker(x) for x in to_check)
            hmap = dl.get_hist(tks)
            for x in to_check:
                df_x = hmap.get(x)
                res[x] = bool(df_x is not None and not df_x.empty)
        except Exception:
            for x in to_check:
                res[x] = bool(re.match(r"^[A-Z0-9&\-]{2,20}$", x))
    return res

def _bg_smarteye_prewarm(profs: dict):
    try:
        codes = get_shared_codes()
        if not codes: return
        parsed_map = {tf: parse_pine(codes[tf], tf) for tf in TFS if codes.get(tf)}
        if not parsed_map: return
        all_syms = set()
        for u_inf in profs.values():
            if not isinstance(u_inf, dict): continue
            for wd in u_inf.get("wls", {}).values(): all_syms.update(dl.clean_syms(wd.get("stocks", "")))
        if not all_syms: return
        dmap = dl.get_hist(tuple(dl.to_yf_ticker(s) for s in sorted(all_syms)))
        se_sent = st.session_state.setdefault("se_sent", set())
        for uch, u_inf in profs.items():
            if not isinstance(u_inf, dict): continue
            for wd in u_inf.get("wls", {}).values():
                se = wd.get("se_prefs", {})
                tok, cid, trig = str(se.get("tg_tok", "")).strip(), str(se.get("tg_cid", "")).strip(), float(se.get("tg_trig", 0.5))
                if not tok or not cid: continue
                for sym in dl.clean_syms(wd.get("stocks", "")):
                    df_s = dmap.get(sym)
                    if df_s is None or df_s.empty: continue
                    cmp = round(float(df_s["Close"].iloc[-1]), 2)
                    for tf, p in parsed_map.items():
                        for z in scan_pine(df_s, p):
                            px, ds = round(z["tp"] if z["d"] == 1 else z["bt"], 2), round(z["bt"] if z["d"] == 1 else z["tp"], 2)
                            if (z["d"] == 1 and cmp < ds) or (z["d"] == -1 and cmp > ds): continue
                            in_z = (ds <= cmp <= px) if z["d"] == 1 else (px <= cmp <= ds)
                            dp = round((cmp - px) / px * 100.0, 2) if px > 0 else 0.0
                            if in_z or abs(dp) <= trig:
                                aid = f"{uch}_{tf}_{sym}_{px}_{z.get('status', '')}"
                                if aid not in se_sent:
                                    se_sent.add(aid)
                                    tg_send(tok, cid, build_normal_msg(se, {"_d": z["d"], "Stock": sym, "TF": tf, "Proximal": px, "Distal": ds, "CMP": cmp, "Dist %": dp, "Status": z.get("status", ""), "Sector (Wt%)": dl.ALL_SEC_MAP.get(sym, "NIFTY 500"), "Watchlist": wd.get("name", "")}))
    except Exception:
        pass

def _start_bg_worker():
    if st.session_state.get("_pjx_bg_started"): return
    st.session_state["_pjx_bg_started"] = True
    def _loop():
        while True:
            try:
                p = dl.load_cloud_profiles()
                if p: _bg_smarteye_prewarm(p)
            except Exception:
                pass
            time.sleep(180)
    threading.Thread(target=_loop, daemon=True).start()

_start_bg_worker()
if "profiles" not in st.session_state: st.session_state.profiles = dl.load_cloud_profiles()
if "auth_user" not in st.session_state: st.session_state.auth_user = None
if not st.session_state.auth_user:
    qp = st.query_params.get("u", "")
    if qp and qp.strip().lower() in st.session_state.profiles: st.session_state.auth_user = qp.strip().lower()
check_and_trigger_smile_popup(enabled=True, interval_sec=1800)

all_user_syms = set(valid_cwl)
for wd in user_wls.values():
    all_user_syms.update(dl.clean_syms(wd.get("stocks", "")))
tks = tuple(dict.fromkeys([dl.to_yf_ticker(s) for s in sorted(all_user_syms)]))
if not tks:
    st.info("Add stocks in the sidebar to begin.")
    st.stop()

with st.spinner("⚡ Syncing live market data..."):
    dmap = dl.get_hist(tks)
if not dmap:
    st.error("⚠️ Data feed unavailable. Click '🔄 Refresh Live Prices' in sidebar.")
    st.stop()

@st.fragment(run_every=30)
def _live_scanner_shell():
    live_dmap = dl.get_hist(tks) or dmap
    render_main_router(
        dmap=live_dmap,
        u_data=u_data,
        uch=uch,
        wch=wch,
        custom_nm=custom_nm,
        cwl=valid_cwl,
        hide_c_cols=hide_c_cols,
        dl=dl,
        col_colors=col_colors,
        all_fields=ALL_FIELDS,
        def_fields=DEF_FIELDS,
        tg_send_fn=tg_send,
        build_msg_fn=build_normal_msg,
    )

_live_scanner_shell()
