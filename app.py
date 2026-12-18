import streamlit as st, json, time
from streamlit_cookies_controller import CookieController
from ds_engine import scan_all_tf
from ui_styles import style_ds_cells, get_move_bg, apply_custom_3
from sector_mindmap import render_mindmap
from smarteye import render_smarteye
import data_loader as dl

st.set_page_config(page_title="PRIJEX | A Stock Market Scanner", page_icon="⚡", layout="wide", initial_sidebar_state="expanded")
st.markdown("""<style>#MainMenu,footer,.stDeployButton,[data-testid="stAppDeployButton"],[data-testid="stStatusWidget"]{display:none!important;}header[data-testid="stHeader"]{background:transparent!important;}[data-testid="stSidebarUserContent"]{max-height:85dvh!important;overflow-y:scroll!important;-webkit-overflow-scrolling:touch!important;padding-bottom:360px!important;}.block-container{padding-top:2.8rem!important;padding-bottom:4.5rem!important;}.hero-box{background:linear-gradient(135deg,#090d16 0%,#111c33 55%,#0a3d3f 100%);border:1px solid rgba(56,189,248,0.3);padding:14px 18px;border-radius:12px;margin-bottom:12px;color:#fff;display:flex;flex-direction:column;justify-content:center;}.hero-title{font-weight:800;font-size:17px;line-height:1.35;color:#f8fafc;letter-spacing:0.4px;}.hero-sub{margin-top:3px;color:#94a3b8;font-size:11.5px;line-height:1.3;}div[data-testid="stRadio"]{position:fixed;bottom:10px;left:50%;transform:translateX(-50%);z-index:999;background:rgba(15,23,42,0.95);backdrop-filter:blur(10px);padding:4px 12px;border-radius:999px;border:1px solid rgba(56,189,248,0.35);box-shadow:0 8px 25px rgba(0,0,0,0.5);width:max-content!important;}div[data-testid="stRadio"]>div{flex-wrap:nowrap!important;gap:4px!important;}div[data-testid="stRadio"] label{margin:0!important;padding:2px 6px!important;}div[data-testid="stRadio"] label p{font-size:18px!important;margin:0!important;}</style><div class="hero-box"><div class="hero-title">⚡ PRIJEX — A STOCK MARKET SCANNER</div><div class="hero-sub">Multi-TF Price Action • Demand & Supply Engine • Sector Mind-Map • SmartEye Alerts</div></div>""", unsafe_allow_html=True)

WLS = [f"Watchlist {i}" for i in range(1, 11)]
ALL_COLS = ["Stock","Zone","TF","All Nearest Zones","Status","Score","CMP","Proximal","Distal","Dist %","Risk %","Leg Move %","Leg Pts","Pattern","Origin","Leg-Out","Vol(x)"]
ALL_SECTORS = ["All","NIFTY IT","NIFTY BANK","NIFTY AUTO","NIFTY PHARMA","NIFTY FMCG","NIFTY METAL","NIFTY ENERGY","NIFTY REALTY","NIFTY INFRA","NIFTY MEDIA","NIFTY PSU BANK","NIFTY PVT BANK","NIFTY FIN SERVICE","NIFTY CONSUMPTION","NIFTY HEALTHCARE","NIFTY OIL & GAS","NIFTY CHEMICALS","NIFTY DEFENCE","NIFTY COMMODITIES","NIFTY CPSE","NIFTY PSE","NIFTY MNC","NIFTY SERVICE","NIFTY CONSUMER DURABLES","NIFTY CAPITAL MARKETS"]
DEF_WB, DEF_CC = {"D":1.0,"W":2.0,"M":5.0,"Q":10.0,"HY":15.0,"Y":20.0}, {"use":False,"stock":"#1e3a5f","chart":"#0f4c5c","price":"#2b2d42"}
if "profiles" not in st.session_state: st.session_state["profiles"] = dl.load_cloud_profiles()
profs = st.session_state["profiles"]
cookies = CookieController()

def _set_ck(v):
    try: cookies.set("pjx_session", v, max_age=86400*90)
    except Exception: pass

def _del_ck():
    try: cookies.remove("pjx_session")
    except Exception: pass

if "auth_user" not in st.session_state:
    qp_u = st.query_params.get("u", "").strip().lower()
    qp_t = st.query_params.get("t", "").strip()
    if qp_u in profs and profs[qp_u].get("pw", "")[:12] == qp_t:
        st.session_state["auth_user"] = qp_u

if "auth_user" not in st.session_state:
    try: all_ck = cookies.getAll() or {}
    except Exception: all_ck = {}
    if not all_ck and not st.session_state.get("_ck_tried"):
        st.session_state["_ck_tried"] = True
        time.sleep(0.35)
        st.rerun()
    ck_val = str(all_ck.get("pjx_session", ""))
    if "|" in ck_val:
        cu, ct = ck_val.split("|", 1)
        if cu in profs and profs[cu].get("pw", "")[:12] == ct:
            st.session_state["auth_user"] = cu
            st.query_params["u"], st.query_params["t"] = cu, ct

if "auth_user" not in st.session_state:
    c1, c2, c3 = st.columns([1, 1.3, 1])
    with c2:
        t_in, t_up = st.tabs(["🔐 Sign In", "✨ Sign Up"])
        with t_in:
            u_in = st.text_input("Username:", key="l_u").strip().lower()
            p_in = st.text_input("Password:", type="password", key="l_p")
            if st.button("Sign In", use_container_width=True):
                h_in = dl.hash_pw(p_in)
                if u_in in profs and profs[u_in].get("pw") == h_in:
                    st.session_state["auth_user"] = u_in
                    st.query_params["u"], st.query_params["t"] = u_in, h_in[:12]
                    _set_ck(f"{u_in}|{h_in[:12]}")
                    st.rerun()
                else: st.error("Invalid Username or Password.")
        with t_up:
            u_new = st.text_input("Choose Username:", key="s_u").strip().lower()
            p_new = st.text_input("Choose Password:", type="password", key="s_p")
            if st.button("Create Account", use_container_width=True):
                if not u_new or len(p_new) < 4: st.warning("Username & min 4-char password required.")
                elif u_new in profs: st.warning("Username already taken.")
                else:
                    h_new = dl.hash_pw(p_new)
                    profs[u_new] = dl.blank_user(h_new)
                    dl.push_profiles_to_github(profs, f"New User {u_new}")
                    st.session_state["auth_user"] = u_new
                    st.query_params["u"], st.query_params["t"] = u_new, h_new[:12]
                    _set_ck(f"{u_new}|{h_new[:12]}")
                    st.rerun()
    st.stop()

uch = st.session_state["auth_user"]
if "wls" not in profs.get(uch, {}): profs[uch] = dl.blank_user(profs.get(uch, {}).get("pw", ""))
_set_ck(f"{uch}|{profs[uch].get('pw', '')[:12]}")
admins = [a.strip().lower() for a in st.secrets.get("ADMIN_USERS", st.secrets.get("ADMIN_USER", "jay khatik")).split(",") if a.strip()]
role_lbl = "🛡️ Admin" if uch in admins else "👤 Member"

b1, b2, b3 = st.sidebar.columns([1, 1, 1.1])
if b1.button("🔄 Refresh", use_container_width=True): st.cache_data.clear(); st.rerun()
save_top = b2.button("💾 Save", use_container_width=True)
if b3.button("🚪 Log Out", use_container_width=True):
    _del_ck(); del st.session_state["auth_user"]; st.query_params.clear(); st.rerun()

with st.sidebar.expander(f"{role_lbl} • {uch.upper()} (Profile)"):
    profs[uch]["lang"] = st.selectbox("🌐 Language / भाषा:", ["English", "हिंदी"], index=0 if profs[uch].get("lang","English")=="English" else 1, key=f"lng_{uch}")
    npw = st.text_input("🔑 Change Password:", type="password", placeholder="Min 4 chars", key=f"npw_{uch}")
    if st.button("Update Password", use_container_width=True) and len(npw) >= 4:
        h_np = dl.hash_pw(npw); profs[uch]["pw"] = h_np; st.query_params["t"] = h_np[:12]; _set_ck(f"{uch}|{h_np[:12]}")
        dl.push_profiles_to_github(profs, f"PW {uch}"); st.toast("✅ Password Updated!")

lang_hi = (profs[uch].get("lang") == "हिंदी")
wch = st.sidebar.selectbox("📋 वॉचलिस्ट:" if lang_hi else "📋 Watchlist:", WLS, format_func=lambda w: f"{w}: {profs[uch]['wls'][w].get('name', w)}", on_change=lambda: st.session_state.update({"nav_icon": "📊"}))
k_id, u_data = f"{uch}_{wch}", profs[uch]["wls"][wch]
custom_nm = st.sidebar.text_input("✏️ नाम:" if lang_hi else "✏️ Watchlist Name:", u_data.get("name", wch), key=f"nm_{k_id}")
cwl = dl.clean_syms(st.sidebar.text_area(f"{custom_nm} ({len(dl.clean_syms(u_data.get('stocks','')))}):", u_data.get("stocks", ""), height=95))
wl = [dl.to_yf_ticker(s) for s in cwl]
saved_wb, saved_cc = u_data.get("wb", DEF_WB), u_data.get("cc", DEF_CC)
with st.sidebar.expander("⚙️ Display & Theme Settings"):
    cc_use = st.checkbox("Custom Row Highlights", bool(saved_cc.get("use", False)), key=f"cc_use_{k_id}")
    ca, cb, cc = st.columns(3)
    cc_st, cc_ch, cc_pr = ca.color_picker("Symbol", saved_cc.get("stock","#1e3a5f"), key=f"cc_stock_{k_id}"), cb.color_picker("Sector", saved_cc.get("chart","#0f4c5c"), key=f"cc_chart_{k_id}"), cc.color_picker("Price", saved_cc.get("price","#2b2d42"), key=f"cc_price_{k_id}")
    wb_cfg = {k: st.slider(f"Neutral Zone {k}%:", 0.0, 50.0, float(saved_wb.get(k, dv)), 0.5, key=f"wb_{k}_{k_id}") for k, dv in DEF_WB.items()}
    cd, cw, cm = st.slider("Lookback Days", 2, 15, 3), st.slider("Lookback Weeks", 1, 12, 2), st.slider("Lookback Months", 1, 12, 3)
    hide_c_cols = st.multiselect("Manage Columns (Hide):", ["Sector", "Vol(x)", "52W High%", "-4%", "-5%", "-6%", "-7%", "-8%", "-9%", "-10%"], default=u_data.get("h_cols", []), key=f"hc_{k_id}")

st.sidebar.markdown("<div style='height:340px;'></div>", unsafe_allow_html=True)

@st.fragment(run_every=30)
def _auto_sync():
    u_data["wb"], u_data["cc"] = wb_cfg, {"use": cc_use, "stock": cc_st, "chart": cc_ch, "price": cc_pr}
    snap = json.dumps({"nm": custom_nm, "st": cwl, "hc": list(hide_c_cols), "dc": list(st.session_state.get(f"dc_{k_id}", u_data.get("ds_cols", ALL_COLS))), "se": u_data.get("se_prefs", {}), "wb": u_data["wb"], "cc": u_data["cc"]}, sort_keys=True)
    if st.session_state.get(f"_snap_{k_id}") not in (None, snap):
        if dl.save_user_state(uch, wch, custom_nm, cwl, hide_c_cols, u_data)[0]: st.toast("☁️ Changes Saved!", icon="✅")
    st.session_state[f"_snap_{k_id}"] = snap
_auto_sync()

if save_top:
    u_data["wb"], u_data["cc"] = wb_cfg, {"use": cc_use, "stock": cc_st, "chart": cc_ch, "price": cc_pr}
    ok, msg = dl.save_user_state(uch, wch, custom_nm, cwl, hide_c_cols, u_data)
    st.toast("✅ Changes Saved!", icon="✅") if ok else st.warning(msg)

sec = st.radio("nav", ["📊", "🎯", "🗺️", "👁️"], horizontal=True, label_visibility="collapsed", key="nav_icon")
if sec == "🗺️": render_mindmap(); st.stop()

with st.spinner(f"Loading {len(wl)} instruments..."): dmap = dl.get_hist(tuple(wl))
if not dmap: st.warning("Add stock symbols in the left sidebar."); st.stop()
if sec == "👁️": render_smarteye(dmap, u_data, uch, wch, custom_nm, cwl, hide_c_cols, dl); st.stop()

saved_g, saved_tfs, saved_cols = u_data.get("g", {}), u_data.get("tfs", dl.default_tf_cfgs()), [c for c in u_data.get("ds_cols", ALL_COLS) if c in ALL_COLS] or ALL_COLS

if sec == "🎯":
    with st.expander("⚙️ Scanner Filters & Parameters"):
        live_tfs = {tk: {"legin":c1.slider(f"{tk} In%",0.5,40.0,float(d["legin"]),0.5,key=f"li_{k_id}_{tk}"),"b_rng":c2.slider(f"{tk} Rng%",0.5,25.0,float(d["b_rng"]),0.5,key=f"br_{k_id}_{tk}"),"b_body":c3.slider(f"{tk} Body%",30,80,int(d["b_body"]),5,key=f"bb_{k_id}_{tk}"),"legout":c4.slider(f"{tk} Out%",1.0,80.0,float(d["legout"]),1.0,key=f"lo_{k_id}_{tk}"),"max_z":1} for tab, tk in zip(st.tabs(["1Y","6M","3M","1M","1W","1D"]), ["1Y","6M","3M","1M","1W","1D"]) for d, (c1,c2,c3,c4) in [(saved_tfs.get(tk, dl.default_tf_cfgs()[tk]), tab.columns(4))]}
        g1,g2,g3,g4,g5,g6 = st.columns(6)
        gcfg = {"max_b":g1.slider("Base",1,4,int(saved_g.get("max_b",3)),key=f"mb_{k_id}"),"min_vol":g2.slider("Vol(x)",0.5,3.0,float(saved_g.get("min_vol",1.0)),0.1,key=f"mv_{k_id}"),"fresh":g3.selectbox("Fresh",["100% Untested","Allow Tested"],key=f"fr_{k_id}"),"ema":g4.selectbox("EMA",["Off","Above 20 EMA","Above 50 EMA"],key=f"em_{k_id}"),"near":g5.slider("Near%",1.0,10.0,float(saved_g.get("near",3.5)),0.5,key=f"nr_{k_id}"),"gap":g6.checkbox("Gap",bool(saved_g.get("gap",False)),key=f"gp_{k_id}")}
        f1,f2,f3,f4 = st.columns(4)
        tfv, zf, cf, sf = f1.selectbox("TF:",["All Timeframes","1Y","6M","3M","1M","1W","1D"],key=f"tfv_{k_id}"), f2.selectbox("Zone:",["All","🟢 DEMAND","🔴 SUPPLY"],key=f"zf_{k_id}"), f3.selectbox("Multi-TF:",["All","🌟 2+ TFs Active","🔥 3 TFs Active"],key=f"cf_{k_id}"), f4.selectbox("Score:",["All","A+ (9-10/10)","A & A+ (7-10/10)"],key=f"sf_{k_id}")
        dcols = st.multiselect("Visible Columns:", ALL_COLS, default=saved_cols, key=f"dc_{k_id}") or ["Stock"]
    df_ds = scan_all_tf(dmap, live_tfs, gcfg, tf_filter=tfv, z_filter=zf)
    if df_ds.empty: st.info("No zones matched."); st.stop()
    if cf == "🌟 2+ TFs Active": df_ds = df_ds[df_ds["_tfc"] >= 2]
    elif cf == "🔥 3 TFs Active": df_ds = df_ds[df_ds["_tfc"] >= 3]
    if sf == "A+ (9-10/10)": df_ds = df_ds[df_ds["_sc"] >= 9]
    elif sf == "A & A+ (7-10/10)": df_ds = df_ds[df_ds["_sc"] >= 7]
    df_ds = df_ds.sort_values(["_p","_ad","_tfc","_sc"], ascending=[True,True,False,False])
    st.dataframe(df_ds[dcols].style.apply(lambda r: apply_custom_3(r, style_ds_cells(r), cc_use, cc_st, cc_ch, cc_pr), axis=1).format({k:"{:.2f}" for k in ["CMP","Proximal","Distal","Dist %","Risk %","Leg Move %","Leg Pts","Vol(x)"] if k in dcols}), use_container_width=True, height=600)
    st.stop()

df = dl.candle_df(dmap, cd, cw, cm)
if df is None or df.empty: st.warning("No valid data loaded."); st.stop()
df["Sector"] = df.get("Sector", "NIFTY").fillna("NIFTY").astype(str)
sec_opts = list(dict.fromkeys(ALL_SECTORS + sorted(df["Sector"].unique().tolist())))
st.session_state.setdefault(f"wl_sec_{k_id}", "All")

with st.expander(f"⚙️ {custom_nm} • Sector, Trend & Sort Filters"):
    c_f1, c_f2, c_f3 = st.columns(3)
    p_wsec = c_f1.selectbox("Sector:", sec_opts, index=None, placeholder=f"Active: {st.session_state[f'wl_sec_{k_id}']}", key=f"wsec_{k_id}")
    if p_wsec: st.session_state[f"wl_sec_{k_id}"] = p_wsec
    flt = c_f2.selectbox("Trend Filter:", ["All", "3W Green (W0,W-1,W-2 > 0)", "2M Green (M0,M-1 > 0)", "Vol Spike >= 1.5x"], key=f"flt_{k_id}")
    sort_m = c_f3.selectbox("Sort Order:", ["All", "🚀 Top Gainers", "🔻 Top Losers"], key=f"srt_{k_id}")

if st.session_state[f"wl_sec_{k_id}"] != "All": df = df[df["Sector"] == st.session_state[f"wl_sec_{k_id}"]]
if flt == "3W Green (W0,W-1,W-2 > 0)": df = df[(df["W0%"]>0)&(df["W-1%"]>0)&(df["W-2%"]>0)]
elif flt == "2M Green (M0,M-1 > 0)": df = df[(df["M0%"]>0)&(df["M-1%"]>0)]
elif flt == "Vol Spike >= 1.5x": df = df[df["Vol(x)"]>=1.5]

def show_t(data, sc, cols, w_lim=0.0):
    vc = [c for c in cols if c in data.columns and c not in hide_c_cols and not any(h in c for h in hide_c_cols if h.startswith("-"))]
    t = data.sort_values(sc, ascending=(sort_m == "🔻 Top Losers")).head(30 if sort_m != "All" else len(data))
    pc = [c for c in vc if "%" in c and c != "52W High%"]
    st.dataframe(t[vc].style.apply(lambda r: apply_custom_3(r, [get_move_bg(r[sc],0.0) if c in ["Stock","Price"] else (get_move_bg(r[c],w_lim) if c in pc else "") for c in r.index], cc_use, cc_st, cc_ch, cc_pr), axis=1).format(precision=2), use_container_width=True, height=580)

t1, t2, t3, t4, t5, t6 = st.tabs(["1️⃣ Daily", "2️⃣ Weekly", "3️⃣ Monthly", "4️⃣ Quarterly", "5️⃣ Half-Yr", "6️⃣ Yearly"])
b, sn = ["Stock","Sector","Price"], lambda p, n: [f"{p}0%"] + [f"{p}-{i}%" for i in range(1, n + 1)]
with t1: show_t(df, "D0%", b + sn("D", 10) + ["Vol(x)","52W High%",f"Last {cd}D%",f"Last {cw}W%",f"Last {cm}M%"], wb_cfg["D"])
with t2: show_t(df, "W0%", b + sn("W", 6), wb_cfg["W"])
with t3: show_t(df, "M0%", b + sn("M", 6), wb_cfg["M"])
with t4: show_t(df, "Q0%", b + sn("Q", 6), wb_cfg["Q"])
with t5: show_t(df, "HY0%", b + sn("HY", 6), wb_cfg["HY"])
with t6: show_t(df, "Y0%", b + sn("Y", 6), wb_cfg["Y"])
    
