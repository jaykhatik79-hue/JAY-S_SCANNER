import streamlit as st, requests, json, os, base64, hashlib

LOCAL_FILE = "user_profiles.json"
WLS = [f"Watchlist {i}" for i in range(1, 11)]

def _gh_cfg():
    return st.secrets.get("GITHUB_TOKEN", ""), st.secrets.get("GITHUB_REPO", "jaykhatik79-hue/JAY-S_SCANNER"), st.secrets.get("GITHUB_BRANCH", "main")

def _hash_pw(pw):
    return hashlib.sha256(str(pw).strip().encode()).hexdigest()

def default_tf_cfgs():
    return {"1Y":{"legin":10.0,"b_rng":8.0,"b_body":60,"legout":15.0,"max_z":1},"6M":{"legin":8.0,"b_rng":6.0,"b_body":60,"legout":12.0,"max_z":1},"3M":{"legin":6.0,"b_rng":5.0,"b_body":60,"legout":10.0,"max_z":1},"1M":{"legin":4.0,"b_rng":3.5,"b_body":60,"legout":6.0,"max_z":1},"1W":{"legin":2.5,"b_rng":2.5,"b_body":60,"legout":4.0,"max_z":1},"1D":{"legin":1.5,"b_rng":1.5,"b_body":60,"legout":2.5,"max_z":1}}

def _blank_user(pw_hash=""):
    return {"pw": pw_hash, "wls": {w: {"name": w, "stocks": "RELIANCE, TCS, HDFCBANK, INFY, SBIN" if w=="Watchlist 1" else ""} for w in WLS}}

def load_cloud_profiles():
    tok, repo, br = _gh_cfg()
    if tok and repo:
        api = "".join(map(chr,[104,116,116,112,115,58,47,47,97,112,105,46,103,105,116,104,117,98,46,99,111,109,47,114,101,112,111,115,47])) + f"{repo}/contents/{LOCAL_FILE}?ref={br}"
        try:
            r = requests.get(api, headers={"Authorization":f"Bearer {tok}","Accept":"application/vnd.github+json"}, timeout=8)
            if r.status_code == 200:
                d = json.loads(base64.b64decode(r.json()["content"]).decode())
                if isinstance(d, dict): return d
        except Exception: pass
    if os.path.exists(LOCAL_FILE):
        try:
            with open(LOCAL_FILE, "r") as f: return json.load(f)
        except Exception: pass
    return {}

def push_profiles_to_github(data, msg="Update Workspace"):
    try:
        with open(LOCAL_FILE, "w") as f: json.dump(data, f, indent=2)
    except Exception: pass
    tok, repo, br = _gh_cfg()
    if not tok or not repo: return False, "Missing Token"
    api = "".join(map(chr,[104,116,116,112,115,58,47,47,97,112,105,46,103,105,116,104,117,98,46,99,111,109,47,114,101,112,111,115,47])) + f"{repo}/contents/{LOCAL_FILE}"
    hdr = {"Authorization":f"Bearer {tok}","Accept":"application/vnd.github+json"}
    try:
        rg = requests.get(f"{api}?ref={br}", headers=hdr, timeout=8)
        pl = {"message":msg,"branch":br,"content":base64.b64encode(json.dumps(data,indent=2).encode()).decode()}
        if rg.status_code == 200: pl["sha"] = rg.json().get("sha")
        rp = requests.put(api, headers=hdr, json=pl, timeout=10)
        return (rp.status_code in (200,201)), "Saved" if rp.status_code in (200,201) else f"Err {rp.status_code}"
    except Exception as e: return False, str(e)

def save_user_state(uch, wch, custom_nm, cwl, hide_c_cols, u_data):
    profs = st.session_state.setdefault("profiles", {})
    if uch not in profs: profs[uch] = _blank_user()
    u_data["name"], u_data["stocks"], u_data["h_cols"] = custom_nm, ", ".join(cwl), list(hide_c_cols)
    profs[uch]["wls"][wch] = u_data
    return push_profiles_to_github(profs, f"Save {uch}")
    
