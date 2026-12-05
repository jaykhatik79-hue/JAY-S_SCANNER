import streamlit as st
import yfinance as yf
import pandas as pd
import requests, io

st.set_page_config(page_title="JAY'S SCANNER", page_icon="📈", layout="wide")
st.title("📈 JAY'S STOCK RESEARCH SCANNER")
st.caption("Evening EOD Scanner | Individual Weekly & Monthly Candles + Dhan Charts")

@st.cache_data(ttl=86400)
def get_nifty500():
    try:
        r = requests.get("https://nseindia.com", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        if r.status_code == 200:
            df = pd.read_csv(io.StringIO(r.text))[["Symbol", "Industry"]]
            df["Ticker"] = df["Symbol"] + ".NS"
            return df
    except Exception:
        pass
    fb = [("RELIANCE","Energy"),("TCS","IT"),("HDFCBANK","Finance"),("INFY","IT"),("ICICIBANK","Finance"),("TATAMOTORS","Auto"),("SBIN","Finance"),("TRENT","Retail"),("BEL","Defence"),("HAL","Defence")]
    df = pd.DataFrame(fb, columns=["Symbol", "Industry"])
    df["Ticker"] = df["Symbol"] + ".NS"
    return df

@st.cache_data(ttl=1800, show_spinner=False)
def get_data(tickers, cd, cw, cm):
    if not tickers: return pd.DataFrame()
    raw = yf.download(list(tickers), period="1y", interval="1d", group_by="ticker", progress=False, threads=True)
    rows = []
    for t in tickers:
        try:
            df = raw.copy() if len(tickers) == 1 else raw[t].copy()
            df = df.dropna(subset=["Close"])
            if len(df) < 30: continue
            sym = t.replace(".NS", "")
            c = df["Close"]
            cmp, prev = round(float(c.iloc[-1]), 2), float(c.iloc[-2])
            d1 = round((cmp - prev) / prev * 100, 2)
            v_avg = float(df["Volume"].iloc[-21:-1].mean())
            vol_x = round(float(df["Volume"].iloc[-1]) / v_avg, 2) if v_avg > 0 else 0.0
            h52 = round((cmp - float(df["High"].max())) / float(df["High"].max()) * 100, 2)
            c_d = round((cmp - float(c.iloc[-1 - min(len(c)-1, cd)])) / float(c.iloc[-1 - min(len(c)-1, cd)]) * 100, 2)
            c_w = round((cmp - float(c.iloc[-1 - min(len(c)-1, cw*5)])) / float(c.iloc[-1 - min(len(c)-1, cw*5)]) * 100, 2)
            c_m = round((cmp - float(c.iloc[-1 - min(len(c)-1, cm*21)])) / float(c.iloc[-1 - min(len(c)-1, cm*21)]) * 100, 2)
            wp = c.resample("W-FRI").last().dropna().pct_change() * 100
            wv = [round(float(wp.iloc[-1-i]), 2) if len(wp) > i and pd.notna(wp.iloc[-1-i]) else 0.0 for i in range(7)]
            mp = c.resample("ME").last().dropna().pct_change() * 100
            mv = [round(float(mp.iloc[-1-i]), 2) if len(mp) > i and pd.notna(mp.iloc[-1-i]) else 0.0 for i in range(7)]
            rows.append({
                "Stock": sym, "Chart": f"https://dhan.co:{sym}", "Price": cmp, "Today %": d1, "Vol(x)": vol_x, "52W High%": h52,
                f"Last {cd}D%": c_d, f"Last {cw}W%": c_w, f"Last {cm}M%": c_m,
                "W0%": wv[0], "W-1%": wv[1], "W-2%": wv[2], "W-3%": wv[3], "W-4%": wv[4], "W-5%": wv[5], "W-6%": wv[6],
                "M0%": mv[0], "M-1%": mv[1], "M-2%": mv[2], "M-3%": mv[3], "M-4%": mv[4], "M-5%": mv[5], "M-6%": mv[6]
            })
        except Exception: continue
    return pd.DataFrame(rows)

n500 = get_nifty500()
with st.sidebar:
    if st.button("🔄 Refresh EOD Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    wl_txt = st.text_area("Daily Watchlist (comma separated):", "RELIANCE, TCS, HDFCBANK, TATAMOTORS, SBIN, INFY, TRENT, BEL, HAL, ZOMATO")
    wl = [f"{s.strip().upper()}.NS" for s in wl_txt.split(",") if s.strip()]
    cd = st.slider("Compare Days", 2, 15, 3)
    cw = st.slider("Compare Weeks", 1, 12, 2)
    cm = st.slider("Compare Months", 1, 12, 3)
    flt = st.selectbox("Streak Filter:", ["All", "3W Green (W0,W-1,W-2 > 0)", "2M Green (M0,M-1 > 0)", "Vol Spike >= 1.5x"])

sec = st.radio("Section:", ["⭐ My Watchlist", "🏢 Nifty 500"], horizontal=True)
if sec == "⭐ My Watchlist":
    tks = wl
else:
    s_list = ["All"] + sorted(n500["Industry"].dropna().unique().tolist())
    sec_ch = st.selectbox("Sector:", s_list)
    tks = n500["Ticker"].tolist() if sec_ch == "All" else n500[n500["Industry"] == sec_ch]["Ticker"].tolist()

with st.spinner("Loading market data..."):
    df = get_data(tuple(tks), cd, cw, cm)

if df.empty:
    st.warning("No data loaded. Click Refresh EOD Data.")
    st.stop()

if sec == "🏢 Nifty 500":
    df = df.merge(n500[["Symbol", "Industry"]], left_on="Stock", right_on="Symbol", how="left").drop(columns=["Symbol"])

if flt == "3W Green (W0,W-1,W-2 > 0)": df = df[(df["W0%"]>0) & (df["W-1%"]>0) & (df["W-2%"]>0)]
elif flt == "2M Green (M0,M-1 > 0)": df = df[(df["M0%"]>0) & (df["M-1%"]>0)]
elif flt == "Vol Spike >= 1.5x": df = df[df["Vol(x)"]>=1.5]

def show_tab(data, scol, cols, k):
    m = st.selectbox("Sort:", ["All", "🚀 Top Gainers", "🔻 Top Losers"], key=k)
    t = data.sort_values(scol, ascending=(m=="🔻 Top Losers"))
    if m != "All": t = t.head(25)
    pcols = [c for c in cols if "%" in c and c != "52W High%"]
    st.dataframe(t[cols].style.background_gradient(subset=pcols, cmap="RdYlGn", vmin=-8, vmax=8).format(precision=2), use_container_width=True, height=520, column_config={"Chart": st.column_config.LinkColumn("Chart", display_text="📈 Dhan")})

t1, t2, t3, t4, t5, t6, t7 = st.tabs(["1️⃣ Daily", "2️⃣ Weekly(W0..W-6)", "3️⃣ Monthly(M0..M-6)", "4️⃣ W0 Focus", "5️⃣ W-1 Focus", "6️⃣ M0 Focus", "7️⃣ M-1 Focus"])
base = ["Stock", "Chart", "Price"] + (["Industry"] if "Industry" in df.columns else [])

with t1: show_tab(df, "Today %", base + ["Today %", "Vol(x)", "52W High%", f"Last {cd}D%", f"Last {cw}W%", f"Last {cm}M%"], "k1")
with t2: show_tab(df, "W0%", base + ["W0%", "W-1%", "W-2%", "W-3%", "W-4%", "W-5%", "W-6%"], "k2")
with t3: show_tab(df, "M0%", base + ["M0%", "M-1%", "M-2%", "M-3%", "M-4%", "M-5%", "M-6%"], "k3")
with t4: show_tab(df, "W0%", base + ["W0%", "W-1%", "Today %", "Vol(x)", "52W High%"], "k4")
with t5: show_tab(df, "W-1%", base + ["W-1%", "W0%", "W-2%", "Vol(x)"], "k5")
with t6: show_tab(df, "M0%", base + ["M0%", "M-1%", "W0%", "Vol(x)", "52W High%"], "k6")
with t7: show_tab(df, "M-1%", base + ["M-1%", "M0%", "M-2%", "Vol(x)"], "k7")
          
