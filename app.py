import streamlit as st, json, base64, os, re, time, threading, inspect, urllib.request, urllib.parse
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
                if df_x is not None and not df_x.empty:
                    res[x] = True
                else:
                    res[x] = bool(re.match(r"^[A-Z0-9&\-]{2,20}$", x))
        except Exception:
            for x in to_check:
                res[x] = bool(re.match(r"^[A-Z0-9&\-]{2,20}$", x))
    return res

def _bg_smarteye_prewarm(profs: dict):
    try:
        all_syms = set()
        for u_inf in profs.values():
            if not isinstance(u_inf, dict): continue
            for wd in u_inf.get("wls", {}).values():
                all_syms.update(dl.clean_syms(wd.get("stocks", "")))
        if not all_syms:
            return
        dmap = dl.get_hist(tuple(dl.to_yf_ticker(s) for s in sorted(all_syms)))
        codes = get_shared_codes()
        if not codes:
            return
        parsed_map = {tf: parse_pine(codes[tf], tf) for tf in TFS if codes.get(tf)}
        if not parsed_map:
            return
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
            time.sleep(150)
    threading.Thread(target=_loop, daemon=True).start()

_start_bg_worker()
if "profiles" not in st.session_state: st.session_state.profiles = dl.load_cloud_profiles()
if "auth_user" not in st.session_state: st.session_state.auth_user = None
if not st.session_state.auth_user:
    qp = st.query_params.get("u", "")
    if qp and qp.strip().lower() in st.session_state.profiles: st.session_state.auth_user = qp.strip().lower()
def _fallback_wls():
    fn = getattr(dl, "default_wls", None) or getattr(dl, "get_default_wls", None)
    if callable(fn):
        return fn()
    return {f"Watchlist {i}": {"name": f"Watchlist {i}", "stocks": "RELIANCE, TCS, HDFCBANK" if i == 1 else ""} for i in range(1, 16)}

def _preload_other_watchlists_bg(user_wls_dict: dict, active_wk: str):
    try:
        other_syms = set()
        for wk, wd in user_wls_dict.items():
            if wk != active_wk and isinstance(wd, dict):
                other_syms.update(dl.clean_syms(wd.get("stocks", "")))
        if other_syms:
            tks_other = tuple(dict.fromkeys([dl.to_yf_ticker(s) for s in sorted(other_syms)]))
            dl.get_hist(tks_other)
    except Exception:
        pass

if not st.session_state.auth_user:
    st.markdown("### 🔐 Trader Login & Cloud Sync")
    t1, t2 = st.tabs(["Login to Profile", "Create New Trader ID"])
    with t1:
        with st.form("login_form"):
            l_id = st.text_input("Trader Name / ID").strip().lower()
            l_pw = st.text_input("Password", type="password").strip()
            if st.form_submit_button("🔓 Unlock My Watchlists", use_container_width=True):
                profs = dl.load_cloud_profiles(); st.session_state.profiles = profs
                if l_id in profs and profs[l_id].get("password") == l_pw:
                    st.session_state.auth_user = l_id; st.query_params["u"] = l_id; st.rerun()
                else: st.error("Invalid Trader ID or Password.")
    with t2:
        with st.form("reg_form"):
            r_id = st.text_input("Choose Trader Name / ID").strip().lower()
            r_pw = st.text_input("Create Password", type="password").strip()
            if st.form_submit_button("☁️ Create & Sync Profile", use_container_width=True):
                profs = dl.load_cloud_profiles()
                if not r_id or not r_pw: st.warning("Please enter both ID and Password.")
                elif r_id in profs: st.error("Trader ID already exists.")
                else:
                    profs[r_id] = {"password": r_pw, "wls": _fallback_wls()}; st.session_state.profiles = profs
                    ok, msg = dl.push_profiles_to_github(profs, f"New trader {r_id}")
                    if ok: st.session_state.auth_user = r_id; st.query_params["u"] = r_id; st.rerun()
                    else: st.error(msg)
    st.stop()

uch = st.session_state.auth_user
u_prof = st.session_state.profiles.get(uch) or {"password": "", "wls": _fallback_wls()}
if "wls" not in u_prof: u_prof = {"password": "", "wls": _fallback_wls()}
user_wls = u_prof["wls"]

with st.sidebar:
    c_u1, c_u2 = st.columns([3, 1])
    c_u1.markdown(f"**👤 `{uch.upper()}`**")
    if c_u2.button("🚪", help="Logout"):
        st.session_state.auth_user = None; st.query_params.clear(); st.rerun()
    if st.button("🔄 Refresh Live Prices", use_container_width=True):
        st.cache_data.clear(); st.rerun()
    st.markdown("---")
    wl_keys = list(user_wls.keys())
    c_wl1, c_wl2 = st.columns([3.2, 1])
    wch = c_wl1.selectbox("Select Watchlist", wl_keys, format_func=lambda k: f"{k} — {user_wls[k].get('name', k)}", label_visibility="collapsed")
    if c_wl2.button("➕", help="Create New Watchlist", use_container_width=True):
        nxt_idx = len(wl_keys) + 1
        while f"Watchlist {nxt_idx}" in user_wls:
            nxt_idx += 1
        nk = f"Watchlist {nxt_idx}"
        user_wls[nk] = {"name": nk, "stocks": ""}
        dl.push_profiles_to_github(st.session_state.profiles, f"Add {nk} {uch}")
        st.rerun()
    u_data = user_wls[wch]
    custom_nm = st.text_input("Rename Watchlist", value=u_data.get("name", wch), key=f"nm_{uch}_{wch}")
    raw_stks = st.text_area("Edit Stocks / Indices (comma separated)", value=u_data.get("stocks", ""), height=180, key=f"st_{uch}_{wch}")
    cwl = dl.clean_syms(raw_stks)
    val_map = _validate_symbols_batch(tuple(cwl))
    valid_cwl = [s for s in cwl if val_map.get(s, True)]
    bad_cwl = [s for s in cwl if not val_map.get(s, True)]
    if bad_cwl:
        st.warning(f"⚠️ Unrecognized: {', '.join(bad_cwl[:15])}")
    col_colors = u_data.setdefault("col_colors", {"1D": "#38bdf8", "1W": "#a78bfa", "1M": "#fbbf24", "3M": "#34d399", "6M": "#f472b6", "1Y": "#fb923c"})
    with st.expander("🎨 Timeframe Colors", expanded=False):
        cc1, cc2, cc3 = st.columns(3)
        col_colors["1D"] = cc1.color_picker("1D", col_colors.get("1D", "#38bdf8"), key=f"c1d_{uch}_{wch}")
        col_colors["1W"] = cc2.color_picker("1W", col_colors.get("1W", "#a78bfa"), key=f"c1w_{uch}_{wch}")
        col_colors["1M"] = cc3.color_picker("1M", col_colors.get("1M", "#fbbf24"), key=f"c1m_{uch}_{wch}")
        cc4, cc5, cc6 = st.columns(3)
        col_colors["3M"] = cc4.color_picker("3M", col_colors.get("3M", "#34d399"), key=f"c3m_{uch}_{wch}")
        col_colors["6M"] = cc5.color_picker("6M", col_colors.get("6M", "#f472b6"), key=f"c6m_{uch}_{wch}")
        col_colors["1Y"] = cc6.color_picker("1Y", col_colors.get("1Y", "#fb923c"), key=f"c1y_{uch}_{wch}")
    with st.expander("🙈 Hide Columns", expanded=False):
        hide_c_cols = st.multiselect("Select Columns", ["1D", "1W", "1M", "3M", "6M", "1Y"], default=u_data.get("hide_c", []), key=f"hc_{uch}_{wch}")
    if st.button("💾 Save", type="primary", use_container_width=True, key=f"sv_{uch}_{wch}"):
        u_data["col_colors"] = col_colors
        ok, msg = dl.save_user_state(uch, wch, custom_nm, valid_cwl, hide_c_cols, u_data)
        if ok:
            st.toast(f"✅ Saved {len(valid_cwl)} Stocks!", icon="✅")
            st.rerun()
        else:
            st.warning(msg)

check_and_trigger_smile_popup(enabled=True, interval_sec=1800)

tks = tuple(dict.fromkeys([dl.to_yf_ticker(s) for s in valid_cwl]))
if not tks:
    st.info("Add stock symbols or names in the left sidebar.")
    st.stop()

with st.spinner("⚡ Syncing live market data..."):
    dmap = dl.get_hist(tks)
if not dmap:
    st.error("⚠️ Data feed unavailable. Click '🔄 Refresh Live Prices' in sidebar.")
    st.stop()

threading.Thread(target=_preload_other_watchlists_bg, args=(dict(user_wls), wch), daemon=True).start()

@st.fragment(run_every=30)
def _live_scanner_shell():
    live_dmap = dl.get_hist(tks) or dmap
    _cand = {
        "dmap": live_dmap,
        "u_data": u_data,
        "uch": uch,
        "wch": wch,
        "custom_nm": custom_nm,
        "cwl": valid_cwl,
        "hide_c_cols": hide_c_cols,
        "dl": dl,
        "col_colors": col_colors,
        "profs": st.session_state.profiles,
        "profiles": st.session_state.profiles,
        "u_prof": u_prof,
        "user_wls": user_wls,
        "all_fields": ALL_FIELDS,
        "def_fields": DEF_FIELDS,
        "tg_send": tg_send,
        "tg_send_fn": tg_send,
        "build_normal_msg": build_normal_msg,
        "build_msg_fn": build_normal_msg,
    }
    sig = inspect.signature(render_main_router)
    kw = {}
    for pname, pobj in sig.parameters.items():
        if pname in _cand:
            kw[pname] = _cand[pname]
        elif pobj.default is not inspect.Parameter.empty:
            kw[pname] = pobj.default
        else:
            kw[pname] = None
    render_main_router(**kw)

_live_scanner_shell()
