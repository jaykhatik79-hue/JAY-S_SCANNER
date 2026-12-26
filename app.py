import streamlit as st, json, base64, os, re, time, threading, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from sector_mindmap import render_mindmap
from smarteye import render_smarteye
from views import render_wl_tab
from se_view import tg_send, ALL_FIELDS, DEF_FIELDS, build_normal_msg
from se_engine import TFS, get_shared_codes, parse_pine, scan_pine
from smile_popups import check_and_trigger_smile_popup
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
    f"<div class=\"hero-sub\">Multi-TF Price Action • Sector Mind-Map • SmartEye Institutional Alerts</div></div>",
    unsafe_allow_html=True,
)
WLS = [f"Watchlist {i}" for i in range(1, 21)]
COLOR_COLS = ["Stock","Sector","Sector (Wt%)","Price","D0%","D-1%","D-2%","W0%","W-1%","M0%","Q0%","HY0%","Y0%","Vol(x)","52W High%","TF","Status","CMP","Proximal","Distal","Dist %","Leg-Out %","Watchlist"]
DEF_WB = {"D":1.0,"W":2.0,"M":5.0,"Q":10.0,"HY":15.0,"Y":20.0}

@st.cache_data(ttl=86400, show_spinner=False)
def _lookup_nse_symbol(raw_token: str) -> str | None:
    tok = re.sub(r"\s+", " ", str(raw_token or "").strip())
    if not tok: return None
    up = tok.upper().replace(".NS", "").replace(".BO", "")
    known = set(getattr(dl, "ALL_SEC_MAP", {}).keys()) | set(getattr(dl, "ALL_IDX_NAMES", [])) | set(getattr(dl, "STK_WT", {}).keys())
    if up in known: return up
    if re.fullmatch(r"[A-Z0-9&-]{2,18}", up) and " " not in tok:
        try:
            chk = dl.get_hist((dl.to_yf_ticker(up),))
            if chk and dl.to_yf_ticker(up) in chk and not chk[dl.to_yf_ticker(up)].empty: return up
        except Exception: pass
    try:
        q = urllib.parse.quote(tok)
        url = f"https://yahoo.com{q}&quotesCount=6&newsCount=0"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for item in data.get("quotes", []):
            sym_yf, exch = str(item.get("symbol", "")).upper(), str(item.get("exchange", "")).upper()
            if sym_yf.endswith(".NS") or exch in ("NSI", "NSE"):
                clean = sym_yf.replace(".NS", "").strip()
                if clean: return clean
    except Exception: pass
    return None

def _resolve_watchlist_input(raw_text: str) -> tuple[list[str], list[str], list[str]]:
    parts = [x.strip() for x in re.split(r"[\n,;]+", str(raw_text or "")) if x.strip()]
    final_syms, added_msgs, invalid_msgs, seen = [], [], [], set()
    for item in parts:
        up_raw = item.upper().replace(".NS", "")
        resolved = _lookup_nse_symbol(item)
        if resolved:
            if resolved not in seen: seen.add(resolved); final_syms.append(resolved)
            if up_raw != resolved: added_msgs.append(f"{item} → {resolved}")
        else: invalid_msgs.append(item)
    return final_syms, added_msgs, invalid_msgs

@st.cache_resource
def _bg_scanner_state():
    return {"running": False, "last_ts": 0.0, "syms": ()}

def _start_bg_prewarmer(all_syms: tuple[str, ...]):
    state = _bg_scanner_state()
    if state["running"] or (time.time() - state["last_ts"] < 180 and set(all_syms).issubset(set(state["syms"]))): return
    state["running"], state["syms"] = True, all_syms
    def _worker():
        try:
            if not all_syms: return
            tks = tuple(dict.fromkeys(dl.to_yf_ticker(s) for s in all_syms))
            dmap_bg = dl.get_hist(tks)
            if hasattr(dl, "get_auto_sectors"):
                asecs_map = dl.get_auto_sectors(tuple(sorted(dmap_bg.keys())))
                asecs = tuple(sorted({("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v) for v in asecs_map.values() if ("NIFTY FIN SERVICE" if v in ("NIFTY PVT FIN", "NIFTY PSU FIN") else v) in dl.ALL_IDX_NAMES}))
                if hasattr(dl, "get_live_sector_weights") and asecs: dl.get_live_sector_weights(asecs)
            codes = get_shared_codes()
            parsed = {tf: parse_pine(codes[tf], tf) for tf in TFS if codes.get(tf)}
            def _warm_one(item):
                _, df_s = item
                if df_s is not None and not df_s.empty:
                    for p in parsed.values():
                        try: scan_pine(df_s, p)
                        except Exception: pass
            with ThreadPoolExecutor(max_workers=12) as ex: list(ex.map(_warm_one, list(dmap_bg.items())))
        except Exception: pass
        finally: state["last_ts"], state["running"] = time.time(), False
    threading.Thread(target=_worker, daemon=True).start()
if "profiles" not in st.session_state: st.session_state["profiles"] = dl.load_cloud_profiles()
profs = st.session_state["profiles"]
if "auth_user" not in st.session_state:
    qp_u, qp_t = st.query_params.get("u", "").strip().lower(), st.query_params.get("t", "").strip()
    if qp_u in profs and profs[qp_u].get("pw", "")[:12] == qp_t: st.session_state["auth_user"] = qp_u

if "auth_user" not in st.session_state:
    c1, c2, c3 = st.columns([1, 1.3, 1])
    with c2:
        t_in, t_up = st.tabs(["🔐 Sign In", "✨ Sign Up"])
        with t_in:
            u_in, p_in = st.text_input("Username:", key="l_u").strip().lower(), st.text_input("Password:", type="password", key="l_p")
            if st.button("Sign In", use_container_width=True):
                h_in = dl.hash_pw(p_in)
                if u_in in profs and profs[u_in].get("pw") == h_in: st.session_state["auth_user"] = u_in; st.query_params["u"], st.query_params["t"] = u_in, h_in[:12]; st.rerun()
                else: st.error("Invalid Username or Password.")
        with t_up:
            u_new, p_new = st.text_input("Choose Username:", key="s_u").strip().lower(), st.text_input("Choose Password:", type="password", key="s_p")
            if st.button("Create Account", use_container_width=True):
                if not u_new or len(p_new) < 4: st.warning("Username & min 4-char password required.")
                elif u_new in profs: st.warning("Username already taken.")
                else:
                    h_new = dl.hash_pw(p_new); profs[u_new] = dl.blank_user(h_new)
                    for w in WLS: profs[u_new]["wls"].setdefault(w, {"name": w, "stocks": "", "h_cols": []})
                    dl.push_profiles_to_github(profs, f"New User {u_new}"); st.session_state["auth_user"] = u_new; st.query_params["u"], st.query_params["t"] = u_new, h_new[:12]; st.rerun()
    st.stop()

uch = st.session_state["auth_user"]
if "wls" not in profs.get(uch, {}): profs[uch] = dl.blank_user(profs.get(uch, {}).get("pw", ""))
for w in WLS: profs[uch]["wls"].setdefault(w, {"name": w, "stocks": "", "h_cols": []})
_start_bg_prewarmer(tuple(dict.fromkeys(s for w in WLS for s in dl.clean_syms(profs[uch]["wls"][w].get("stocks", "")))))

admins = [a.strip().lower() for a in st.secrets.get("ADMIN_USERS", st.secrets.get("ADMIN_USER", "jay khatik")).split(",") if a.strip()]
role_lbl = "🛡️ Admin" if uch in admins else "👤 Member"
b1, b2, b3 = st.sidebar.columns([1, 1, 1.1])
if b1.button("🔄 Refresh", use_container_width=True): st.cache_data.clear(); st.rerun()
save_top = b2.button("💾 Save", use_container_width=True)
if b3.button("🚪 Log Out", use_container_width=True): del st.session_state["auth_user"]; st.query_params.clear(); st.rerun()

wch = st.sidebar.selectbox("📋 Watchlist (1-20):", WLS, format_func=lambda w: f"{w}: {profs[uch]['wls'][w].get('name', w)}", on_change=lambda: st.session_state.update({"nav_icon": "📊"}))
k_id, u_data = f"{uch}_{wch}", profs[uch]["wls"][wch]
custom_nm = st.sidebar.text_input("✏️ Watchlist Name:", u_data.get("name", wch), key=f"nm_{k_id}")
raw_wl_txt = st.sidebar.text_area(f"{custom_nm} ({len(dl.clean_syms(u_data.get('stocks','')))}):", u_data.get("stocks", ""), height=95, placeholder="Enter symbol (RELIANCE) or name (Tata Motors)...")
cwl, added_mapped, invalid_entries = _resolve_watchlist_input(raw_wl_txt)
if added_mapped: st.sidebar.success("✅ Added: " + ", ".join(added_mapped))
if invalid_entries: st.sidebar.error("❌ Invalid: " + ", ".join(invalid_entries))
wl = [dl.to_yf_ticker(s) for s in cwl]
saved_wb, col_colors = u_data.get("wb", DEF_WB), profs[uch].setdefault("global_col_colors", u_data.get("col_colors", {}))
with st.sidebar.expander(f"{role_lbl} • {uch.upper()} (Profile, Telegram & Admin)"):
    profs[uch]["lang"] = st.selectbox("🌐 Language / भाषा:", ["English", "हिंदी"], index=0 if profs[uch].get("lang","English")=="English" else 1, key=f"lng_{uch}")
    profs[uch]["smile_pop"] = st.checkbox("😄 30-Min Smile & Break Card", bool(profs[uch].get("smile_pop", True)), key=f"smpop_{uch}")
    npw = st.text_input("🔑 Change Password:", type="password", placeholder="Min 4 chars", key=f"npw_{uch}")
    if st.button("Update Password", use_container_width=True) and len(npw) >= 4:
        h_np = dl.hash_pw(npw); profs[uch]["pw"] = h_np; st.query_params["t"] = h_np[:12]; dl.push_profiles_to_github(profs, f"PW {uch}"); st.toast("✅ Password Updated!")
    st.markdown("---")
    st.markdown("**📲 Telegram SmartEye Alerts**")
    se = u_data.setdefault("se_prefs", {"prox_rng":1.5,"tg_trig":0.5,"tg_tok":"","tg_cid":"","tg_head":"🚨 PRIJEX Sniper Alert","tg_foot":"","tg_fields":DEF_FIELDS,"auto_run":True})
    se["tg_trig"] = st.slider("📲 Alert Trigger %:", 0.0, 3.0, float(se.get("tg_trig",0.5)), 0.05, key=f"setr_{uch}_{wch}")
    se["tg_tok"] = st.text_input("🤖 Telegram Bot Token:", se.get("tg_tok",""), type="password", key=f"set_{uch}_{wch}")
    se["tg_cid"] = st.text_input("💬 Telegram Chat ID:", se.get("tg_cid",""), key=f"sec_{uch}_{wch}")
    se["tg_head"] = st.text_input("✍️ Message Header:", se.get("tg_head","🚨 PRIJEX Sniper Alert"), key=f"seh_{uch}_{wch}")
    se["tg_fields"] = st.multiselect("✅ Details to Send:", ALL_FIELDS, default=[f for f in se.get("tg_fields", DEF_FIELDS) if f in ALL_FIELDS], key=f"sef_{uch}_{wch}")
    se["tg_foot"] = st.text_input("✍️ Message Footer:", se.get("tg_foot",""), key=f"seft_{uch}_{wch}")
    se["auto_run"] = st.checkbox("🔔 Live Alerts On", bool(se.get("auto_run",True)), key=f"sea_{uch}_{wch}")
    if st.button("💾 Save Telegram & Send Test", use_container_width=True, key=f"sbtg_{uch}_{wch}"):
        st.session_state["se_sent"] = set()
        for wk in WLS: profs[uch]["wls"][wk]["se_prefs"] = dict(se)
        ok, msg = dl.save_user_state(uch, wch, custom_nm, cwl, u_data.get("h_cols", []), u_data)
        tg_send(se["tg_tok"], se["tg_cid"], build_normal_msg(se, {"_d":1,"Stock":"INFY","Sector (Wt%)":"NIFTY IT • 27.50%","TF":"1D","Status":"🔥 In Zone","CMP":1850.0,"Proximal":1855.0,"Distal":1830.0,"Dist %":-0.27,"Leg-Out %":14.5,"Watchlist":custom_nm}))
        st.toast("✅ Telegram Saved & Preview Sent!", icon="✅") if ok else st.warning(msg)
    if uch in admins:
        st.markdown("---")
        real_u, acl = [u for u in profs if not u.startswith("_")], profs.setdefault("_SE_ACL_", {"approved": list(admins), "pending": []})
        for a in admins:
            if a not in acl["approved"]: acl["approved"].append(a)
        st.markdown(f"**🛡️ Admin Panel ({len(acl['pending'])} Pending • {len(real_u)} Users)**")
        for ru in list(acl["pending"]):
            ac1, ac2, ac3 = st.columns([2, 1, 1]); ac1.write(f"`{ru}`")
            if ac2.button("✅", key=f"app_{ru}"): acl["pending"].remove(ru); acl["approved"].append(ru); dl.push_profiles_to_github(profs, f"Approve {ru}"); st.rerun()
            if ac3.button("❌", key=f"rej_{ru}"): acl["pending"].remove(ru); dl.push_profiles_to_github(profs, f"Reject {ru}"); st.rerun()
        others = [u for u in real_u if u not in admins]
        if others:
            su = st.selectbox("Member:", others, key="adm_su")
            if st.button("🚫 Lock Access" if su in acl["approved"] else "🔓 Unlock Access", use_container_width=True, key="adm_tg"):
                (acl["approved"].remove(su) if su in acl["approved"] else acl["approved"].append(su)); dl.push_profiles_to_github(profs, f"Toggle {su}"); st.rerun()

with st.sidebar.expander("🎨 Column Colors & Display Settings"):
    sel_col = st.selectbox("Select Column to Color:", COLOR_COLS, key=f"scol_{k_id}")
    c_p1, c_p2, c_p3 = st.columns([1.2, 1, 1])
    pick_hex = c_p1.color_picker("Color:", col_colors.get(sel_col, "#1e3a5f"), key=f"phex_{k_id}_{sel_col}")
    if c_p2.button("✅ Apply", key=f"apcol_{k_id}"): col_colors[sel_col] = pick_hex; u_data["col_colors"] = col_colors; dl.save_user_state(uch, wch, custom_nm, cwl, u_data.get("h_cols", []), u_data); st.toast(f"🎨 {sel_col} color saved!"); st.rerun()
    if c_p3.button("🧹 Reset", key=f"rscol_{k_id}"): col_colors.pop(sel_col, None); u_data["col_colors"] = col_colors; dl.save_user_state(uch, wch, custom_nm, cwl, u_data.get("h_cols", []), u_data); st.toast(f"Reset {sel_col}!"); st.rerun()
    if col_colors: st.caption("Active: " + ", ".join([f"{k} ({v})" for k, v in col_colors.items()]))
    wb_cfg = {k: st.slider(f"WhiteBox {k}%:", 0.0, 50.0, float(saved_wb.get(k, dv)), 0.5, key=f"wb_{k}_{k_id}") for k, dv in DEF_WB.items()}
    cd, cw, cm = st.slider("Lookback Days", 2, 15, 3), st.slider("Lookback Weeks", 1, 12, 2), st.slider("Lookback Months", 1, 12, 3)
    hide_c_cols = st.multiselect("Manage Columns (Hide):", ["Sector", "Vol(x)", "52W High%", "-4%", "-5%", "-6%", "-7%", "-8%", "-9%", "-10%"], default=u_data.get("h_cols", []), key=f"hc_{k_id}")

st.sidebar.markdown("<div style='height:340px;'></div>", unsafe_allow_html=True)

@st.fragment(run_every=30)
def _auto_sync():
    u_data["wb"], u_data["col_colors"] = wb_cfg, col_colors
    snap = json.dumps({"nm": custom_nm, "st": cwl, "hc": list(hide_c_cols), "se": u_data.get("se_prefs", {}), "wb": wb_cfg, "cc": col_colors, "sm": profs[uch].get("smile_pop", True)}, sort_keys=True)
    if st.session_state.get(f"_snap_{k_id}") not in (None, snap):
        if dl.save_user_state(uch, wch, custom_nm, cwl, hide_c_cols, u_data)[0]: st.toast("☁️ Changes Saved!", icon="✅")
    st.session_state[f"_snap_{k_id}"] = snap
_auto_sync()

if save_top:
    u_data["wb"], u_data["col_colors"] = wb_cfg, col_colors
    ok, msg = dl.save_user_state(uch, wch, custom_nm, cwl, hide_c_cols, u_data); st.toast("✅ Changes Saved!", icon="✅") if ok else st.warning(msg)

check_and_trigger_smile_popup(enabled=bool(profs[uch].get("smile_pop", True)), interval_sec=1800)
sec = st.radio("nav", ["📊", "🗺️", "👁️"], horizontal=True, label_visibility="collapsed", key="nav_icon")
if sec == "🗺️": render_mindmap(); st.stop()
dmap = dl.get_hist(tuple(wl)) if wl else {}
if not dmap: st.warning("Add stock symbols or names in the left sidebar."); st.stop()
if sec == "👁️": render_smarteye(dmap, u_data, uch, wch, custom_nm, cwl, hide_c_cols, dl, col_colors); st.stop()
render_wl_tab(dmap, dl, custom_nm, k_id, hide_c_cols, wb_cfg, cd, cw, cm, col_colors)
