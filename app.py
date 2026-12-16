import html
from datetime import datetime

import pandas as pd
import streamlit as st

from seo_auditor_core import (
    run_checks, build_report, build_bulk_report, parse_urls, MAX_URLS,
    score_of, counts_of, get_solution, domain_of,
)

st.set_page_config(
    page_title="SEO Auditor | Website Analysis",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------- Design system ----------
st.markdown(r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
:root {
  --navy:#071426; --navy2:#0b1e35; --blue:#087eaa; --cyan:#31c4d9;
  --amber:#f5b942; --ink:#142238; --muted:#718096; --line:#e4ebf2;
  --paper:#f4f7fb; --white:#ffffff;
}
html, body, [class*="css"] {font-family:'DM Sans',sans-serif;}
.stApp {background:var(--paper); color:var(--ink);}
.block-container {max-width:1320px; padding-top:1.15rem; padding-bottom:3rem;}
header[data-testid="stHeader"] {background:transparent;}
#MainMenu, footer {visibility:hidden;}
.topbar {display:flex; align-items:center; justify-content:space-between; padding:10px 2px 18px; border-bottom:1px solid #e5ebf2; margin-bottom:22px;}
.brand {display:flex; align-items:center; gap:12px;}
.brand-mark {width:42px;height:42px;border-radius:13px;background:linear-gradient(145deg,#0b789e,#0b2945);display:flex;align-items:center;justify-content:center;color:#fff;font-size:21px;box-shadow:0 7px 18px #0b789e30;}
.brand-name {font-family:Manrope,sans-serif;font-size:19px;font-weight:800;letter-spacing:-.5px;color:#10243d;line-height:1.1;}
.brand-sub {font-size:11px;color:#7a899c;margin-top:3px;letter-spacing:.5px;}
.top-pill {border:1px solid #dce6ef;background:#fff;color:#617287;border-radius:30px;padding:7px 12px;font-size:11px;font-weight:700;letter-spacing:.4px;}
.hero {background:radial-gradient(circle at 85% 15%,#1d7790 0,transparent 32%),linear-gradient(115deg,#071426 0%,#0b2b49 62%,#0a5270 100%);border-radius:22px;padding:31px 34px 29px;color:#fff;position:relative;overflow:hidden;margin-bottom:22px;box-shadow:0 14px 35px #0c29451c;}
.hero:after {content:'';position:absolute;width:250px;height:250px;border:1px solid #ffffff18;border-radius:50%;right:65px;top:-120px;box-shadow:0 0 0 35px #ffffff08,0 0 0 70px #ffffff05;}
.hero-kicker {color:#7ee5ed;font-size:10px;font-weight:800;letter-spacing:2px;text-transform:uppercase;margin-bottom:11px;}
.hero h1 {font-family:Manrope,sans-serif;color:#fff;font-size:34px;line-height:1.15;font-weight:800;letter-spacing:-1.1px;margin:0 0 9px;}
.hero p {color:#d0e0ed;font-size:14px;margin:0;max-width:620px;line-height:1.65;}
.hero-meta {display:flex;gap:9px;flex-wrap:wrap;margin-top:20px;}
.hero-chip {background:#ffffff12;border:1px solid #ffffff25;border-radius:30px;padding:6px 10px;color:#e6f2f8;font-size:10px;font-weight:700;}
.section-eyebrow {font-size:10px;font-weight:800;letter-spacing:1.6px;color:#0783a8;text-transform:uppercase;margin:5px 0 5px;}
.section-title {font-family:Manrope,sans-serif;font-size:21px;font-weight:800;letter-spacing:-.5px;color:#14263d;margin:0 0 4px;}
.section-copy {font-size:12px;color:#7a899b;margin-bottom:15px;}
.panel {background:#fff;border:1px solid #e4ebf2;border-radius:17px;padding:21px 22px;box-shadow:0 5px 18px #152b4608;margin-bottom:15px;}
.panel-label {font-size:11px;font-weight:800;color:#20364e;margin-bottom:7px;}
.helper {font-size:11px;color:#8290a2;margin-top:5px;}
div[data-testid="stTextArea"] textarea, div[data-testid="stTextInput"] input {border:1px solid #dbe5ee!important;border-radius:10px!important;background:#fbfdff!important;color:#15263d!important;font-size:13px!important;}
div[data-testid="stTextArea"] textarea:focus, div[data-testid="stTextInput"] input:focus {border-color:#0c91b4!important;box-shadow:0 0 0 2px #0c91b41c!important;}
div[data-testid="stSelectbox"] div[data-baseweb="select"] > div {border-radius:10px;border-color:#dbe5ee;background:#fbfdff;}
.stButton>button[kind="primary"] {background:linear-gradient(100deg,#087eaa,#075a80)!important;border:0!important;color:#fff!important;border-radius:10px!important;padding:12px 18px!important;font-weight:800!important;box-shadow:0 7px 16px #087eaa30!important;min-height:45px;}
.stButton>button[kind="primary"]:hover {filter:brightness(1.06);border:0!important;}
.stDownloadButton>button {border:1px solid #cddce8!important;background:#fff!important;color:#17314b!important;border-radius:9px!important;font-weight:700!important;}
div[data-testid="stTabs"] button {font-weight:700;font-size:12px;}
.metric-card {background:#fff;border:1px solid #e3eaf1;border-radius:15px;padding:16px 17px;min-height:105px;box-shadow:0 4px 15px #152b4608;}
.metric-top {display:flex;align-items:center;justify-content:space-between;color:#7a899b;font-size:11px;font-weight:700;}
.metric-value {font-family:Manrope,sans-serif;font-size:29px;font-weight:800;color:#132942;letter-spacing:-1px;margin-top:7px;line-height:1.1;}
.metric-foot {font-size:10px;color:#8795a6;margin-top:5px;}
.score-wrap {display:flex;align-items:center;gap:14px;background:#fff;border:1px solid #e3eaf1;border-radius:15px;padding:16px 18px;box-shadow:0 4px 15px #152b4608;}
.score-circle {width:67px;height:67px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:Manrope,sans-serif;font-size:20px;font-weight:800;color:#10283f;border:6px solid #d9edf2;flex-shrink:0;}
.score-title {font-weight:800;font-size:13px;color:#20364e;}
.score-sub {font-size:10px;color:#8492a3;margin-top:4px;}
.site-heading {background:#0b1e35;color:#fff;border-radius:12px;padding:13px 16px;margin:22px 0 12px;display:flex;align-items:center;justify-content:space-between;gap:12px;}
.site-url {font-size:13px;font-weight:700;overflow-wrap:anywhere;}
.site-tag {font-size:9px;color:#a9dce7;background:#ffffff14;border:1px solid #ffffff25;border-radius:30px;padding:5px 8px;white-space:nowrap;}
.issue-card {background:#fff;border:1px solid #e5ebf1;border-left:4px solid #cbd5e1;border-radius:10px;padding:12px 14px;margin:8px 0;}
.issue-card.fail {border-left-color:#e35d6a;}.issue-card.warn {border-left-color:#e9aa35;}.issue-card.pass {border-left-color:#21a67a;}
.issue-status {font-size:9px;font-weight:800;letter-spacing:1px;margin-bottom:4px;}
.issue-text {font-size:12px;color:#263b52;line-height:1.5;}
.fix-text {font-size:11px;color:#718096;margin-top:6px;line-height:1.5;}
.empty-state {background:#f7fafc;border:1px dashed #d8e2eb;border-radius:12px;padding:18px;color:#7d8b9b;font-size:12px;text-align:center;}
.footer-note {border-top:1px solid #e3eaf1;margin-top:30px;padding-top:14px;color:#8b98a8;font-size:10px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;}
@media(max-width:700px){.hero{padding:24px 21px}.hero h1{font-size:27px}.block-container{padding-left:1rem;padding-right:1rem}.panel{padding:16px}}
</style>
""", unsafe_allow_html=True)

# Header and hero
st.markdown("""
<div class="topbar">
  <div class="brand"><div class="brand-mark">⌕</div><div><div class="brand-name">SEO AUDITOR</div><div class="brand-sub">WEBSITE ANALYSIS SUITE</div></div></div>
  <div class="top-pill">BULK AUDIT · UP TO 5 URLS</div>
</div>
<div class="hero">
  <div class="hero-kicker">Technical clarity. Better search visibility.</div>
  <h1>Find what’s holding<br>your website back.</h1>
  <p>Run a practical on-page and technical SEO review, spot issues, and get clear next steps for every page you audit.</p>
  <div class="hero-meta"><span class="hero-chip">✦ On-page checks</span><span class="hero-chip">↗ Technical signals</span><span class="hero-chip">▤ Actionable recommendations</span><span class="hero-chip">⇩ Downloadable reports</span></div>
</div>
""", unsafe_allow_html=True)

# Input section
st.markdown('<div class="section-eyebrow">01 / Start your audit</div><div class="section-title">Website details</div><div class="section-copy">Add one URL or compare up to five pages in a single run.</div>', unsafe_allow_html=True)
with st.container(border=True):
    left, right = st.columns([1.55, 1], gap="large")
    with left:
        st.markdown('<div class="panel-label">Website URLs</div>', unsafe_allow_html=True)
        urls_raw = st.text_area("Website URLs", placeholder="https://example.com\nhttps://example.com/blog/article", height=112, label_visibility="collapsed", key="urls_input")
        st.markdown('<div class="helper">Enter one URL per line. You can audit up to five URLs at once.</div>', unsafe_allow_html=True)
    with right:
        st.markdown('<div class="panel-label">Target keyword <span style="font-weight:400;color:#8b98a8">(optional)</span></div>', unsafe_allow_html=True)
        keyword = st.text_input("Target keyword", placeholder="e.g. business setup in UAE", label_visibility="collapsed", key="keyword_input")
        st.markdown('<div style="height:13px"></div>', unsafe_allow_html=True)
        st.markdown('<div class="panel-label">Page type</div>', unsafe_allow_html=True)
        mode_label = st.selectbox("Page type", ["Service / website page", "Blog post"], label_visibility="collapsed", key="mode_input")
        st.markdown('<div class="helper">Choose the content type to apply relevant checks.</div>', unsafe_allow_html=True)
    run_col, hint_col = st.columns([1, 2.4], vertical_alignment="center")
    with run_col:
        run = st.button("⌕  Run SEO Audit", type="primary", use_container_width=True)
    with hint_col:
        st.markdown('<div class="helper">Your results stay in this browser session. No account required.</div>', unsafe_allow_html=True)

mode = "blog" if mode_label == "Blog post" else "page"

if run:
    urls = parse_urls(urls_raw.strip())
    if not urls:
        st.error("Please enter at least one valid website URL.")
    elif len(urls) > MAX_URLS:
        st.error(f"You can audit up to {MAX_URLS} URLs at a time. You entered {len(urls)}.")
    else:
        sites = []
        progress = st.progress(0, text="Preparing your audit...")
        for i, url in enumerate(urls, 1):
            with st.spinner(f"Reviewing {domain_of(url)} · {i} of {len(urls)}"):
                results, error, meta = run_checks(url, keyword=keyword, mode=mode)
            sites.append({"url": url, "results": results, "error": error, "meta": meta})
            progress.progress(i / len(urls), text=f"Completed {i} of {len(urls)} pages")
        st.session_state["seo_sites"] = sites
        st.session_state["seo_keyword"] = keyword
        st.session_state["seo_mode"] = mode
        progress.empty()

sites = st.session_state.get("seo_sites", [])
if sites:
    st.markdown('<div class="section-eyebrow" style="margin-top:30px">02 / Audit results</div><div class="section-title">Your SEO overview</div><div class="section-copy">Review the score, prioritize issues, and export a report for your records.</div>', unsafe_allow_html=True)
    valid_sites = [s for s in sites if not s.get("error")]
    if len(valid_sites) > 1:
        total_fail = sum(counts_of(s["results"])["FAIL"] for s in valid_sites)
        total_warn = sum(counts_of(s["results"])["WARN"] for s in valid_sites)
        total_pass = sum(counts_of(s["results"])["PASS"] for s in valid_sites)
        a,b,c,d = st.columns(4)
        for col, label, value, foot in [
            (a,"Pages reviewed",len(sites),"URLs submitted"),
            (b,"Critical issues",total_fail,"Across successful audits"),
            (c,"Warnings",total_warn,"Needs attention"),
            (d,"Passed checks",total_pass,"Across successful audits"),
        ]:
            with col:
                st.markdown(f'<div class="metric-card"><div class="metric-top">{label}</div><div class="metric-value">{value}</div><div class="metric-foot">{foot}</div></div>', unsafe_allow_html=True)
        st.write("")
    for idx, site in enumerate(sites):
        url = site["url"]
        st.markdown(f'<div class="site-heading"><div class="site-url">{html.escape(url)}</div><div class="site-tag">PAGE {idx+1} · {"BLOG" if (site.get("meta") or {}).get("mode", st.session_state.get("seo_mode")) == "blog" else "WEBSITE PAGE"}</div></div>', unsafe_allow_html=True)
        if site.get("error"):
            st.error(site["error"])
            continue
        res = site["results"]
        counts = counts_of(res)
        score = score_of(res)
        score_color = "#15966f" if score >= 80 else ("#d18b20" if score >= 50 else "#d64d5b")
        m1,m2,m3 = st.columns([1.15,1,1], gap="medium")
        with m1:
            st.markdown(f'<div class="score-wrap"><div class="score-circle" style="border-color:{score_color}30;color:{score_color}">{score}</div><div><div class="score-title">SEO health score</div><div class="score-sub">Pass-rate indicator · out of 100</div></div></div>', unsafe_allow_html=True)
        for col, label, value, css, foot in [
            (m2,"Critical issues",counts["FAIL"],"#d64d5b","Prioritize these first"),
            (m3,"Warnings",counts["WARN"],"#c58a27","Review when possible"),
        ]:
            with col:
                st.markdown(f'<div class="metric-card"><div class="metric-top">{label}</div><div class="metric-value" style="color:{css}">{value}</div><div class="metric-foot">{foot}</div></div>', unsafe_allow_html=True)
        tabs = st.tabs(["All checks", f"Critical · {counts['FAIL']}", f"Warnings · {counts['WARN']}", f"Passed · {counts['PASS']}", "Full report"])
        with tabs[0]:
            df = pd.DataFrame([{"Status": s, "Finding": msg} for s, msg in res])
            st.dataframe(df, use_container_width=True, hide_index=True, height=min(480, max(180, 38 * (len(df) + 1))))
        for tab, status in zip(tabs[1:4], ["FAIL", "WARN", "PASS"]):
            with tab:
                items = [msg for s, msg in res if s == status]
                if not items:
                    st.markdown('<div class="empty-state">No checks in this category. Nice work.</div>', unsafe_allow_html=True)
                for item in items:
                    cls = status.lower()
                    st.markdown(f'<div class="issue-card {cls}"><div class="issue-status" style="color:{"#d64d5b" if status=="FAIL" else "#c58a27" if status=="WARN" else "#15966f"}">{status}</div><div class="issue-text">{html.escape(item)}</div></div>', unsafe_allow_html=True)
                    if status in ("FAIL", "WARN"):
                        st.markdown(f'<div class="fix-text">↳ Suggested fix: {html.escape(get_solution(status, item))}</div>', unsafe_allow_html=True)
        with tabs[4]:
            report = build_report(url, res, mode=(site.get("meta") or {}).get("mode", st.session_state.get("seo_mode")))
            st.text_area("Copyable audit report", report, height=300, key=f"report_{idx}_{abs(hash(url))}")
            st.download_button("⇩  Download this report (.txt)", report, file_name=f"seo-audit-{domain_of(url).replace(':','_')}.txt", mime="text/plain", key=f"download_{idx}_{abs(hash(url))}")
    if len(sites) > 1:
        bulk_report = build_bulk_report(sites)
        st.markdown('<div class="panel" style="margin-top:18px"><div class="panel-label">Bulk export</div><div class="helper">Download a combined report for all submitted URLs.</div></div>', unsafe_allow_html=True)
        st.download_button("⇩  Download combined bulk report", bulk_report, file_name="seo-auditor-bulk-report.txt", mime="text/plain")
    st.write("")
    clear_col, _ = st.columns([1, 3])
    with clear_col:
        if st.button("↻  Clear audit results", use_container_width=True):
            st.session_state.pop("seo_sites", None)
            st.rerun()
else:
    st.markdown('''<div class="panel" style="margin-top:24px;text-align:center;padding:28px 18px"><div style="font-size:27px;margin-bottom:8px">⌕</div><div style="font-family:Manrope;font-weight:800;color:#1a3048;font-size:16px">Your audit results will appear here</div><div style="font-size:11px;color:#8290a2;margin-top:5px">Enter a website URL above and run your first SEO audit.</div></div>''', unsafe_allow_html=True)

st.markdown(f'<div class="footer-note"><span>SEO AUDITOR · Built by Shivam Digital Marketer</span><span>Checks publicly accessible pages · {datetime.now().year}</span></div>', unsafe_allow_html=True)
