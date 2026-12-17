import json
from concurrent.futures import ThreadPoolExecutor, as_completed

import streamlit as st

from seo_auditor_core import (
    COL,
    HINT,
    MAX_URLS,
    MODES,
    ORDER,
    build_bulk_report,
    build_compare_report,
    build_report,
    clean,
    compare_pages,
    counts_of,
    domain_of,
    fetch_profile,
    get_solution,
    mark_duplicates,
    parse_urls,
    run_checks,
    score_color,
    score_of,
    short_site,
)

st.set_page_config(
    page_title="SEO Auditor & Competitor Compare",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stApp {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}
.block-container { max-width: 1120px; padding-top: 2rem; padding-bottom: 3rem; }
.hero { text-align: center; padding: 0.4rem 0 1.4rem; }
.hero h1 { font-size: 2.3rem; font-weight: 800; letter-spacing: -0.03em; margin: 0; color: inherit; }
.hero p  { opacity: 0.72; font-size: 1rem; margin: 0.4rem 0 0; }
.card {
    background: var(--secondary-background-color, rgba(128, 128, 128, 0.08));
    border: 1px solid rgba(128, 128, 128, 0.22);
    border-radius: 14px; padding: 1.2rem 1.4rem; margin-bottom: 1rem;
}
.card-title { font-size: 0.98rem; font-weight: 700; margin: 0 0 0.85rem; }
.meta-line  { opacity: 0.75; font-size: 0.86rem; margin: 0.25rem 0 0; }
.score-big  { font-size: 2.6rem; font-weight: 800; line-height: 1; letter-spacing: -0.03em; }
.score-sub  { font-size: 0.78rem; font-weight: 700; text-transform: uppercase;
              letter-spacing: 0.06em; opacity: 0.72; margin-top: 0.35rem; }
.pill { display: inline-block; padding: 0.2rem 0.65rem; border-radius: 999px;
        font-size: 0.78rem; font-weight: 700; margin-right: 0.35rem; }
.row {
    display: flex; align-items: flex-start; gap: 0.7rem;
    padding: 0.65rem 0; border-top: 1px solid rgba(128, 128, 128, 0.16);
    font-size: 0.92rem; line-height: 1.45;
}
.row:first-of-type { border-top: none; padding-top: 0.2rem; }
.tag {
    flex: 0 0 auto; font-size: 0.7rem; font-weight: 800; letter-spacing: 0.04em;
    padding: 0.2rem 0.5rem; border-radius: 6px; margin-top: 0.1rem;
}
.fix-box {
    margin-top: 0.45rem; padding: 0.55rem 0.75rem;
    background: rgba(99, 102, 241, 0.1); border-left: 3px solid #6366f1;
    border-radius: 6px; font-size: 0.84rem;
}
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #4f46e5, #7c3aed) !important;
    color: #ffffff !important; border: none !important; border-radius: 10px !important;
    font-weight: 600 !important; height: 2.8rem !important;
}
.stButton > button[kind="primary"]:hover { opacity: 0.92 !important; }
div[data-testid="stTextArea"] textarea,
div[data-testid="stTextInput"] input { border-radius: 10px !important; }
.cmp-hero {
    background: var(--secondary-background-color, rgba(128, 128, 128, 0.08));
    border: 1px solid rgba(128, 128, 128, 0.22); border-radius: 14px;
    padding: 1.35rem 1.5rem; margin-bottom: 1.1rem;
    display: flex; align-items: center; gap: 1.6rem; flex-wrap: wrap;
}
.cmp-ring {
    width: 96px; height: 96px; border-radius: 50%; flex: 0 0 auto;
    display: flex; align-items: center; justify-content: center;
}
.cmp-ring-inner {
    width: 74px; height: 74px; border-radius: 50%;
    background: var(--background-color, #1e1e2e);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
}
.cmp-num { font-size: 1.45rem; font-weight: 800; line-height: 1; }
.cmp-lbl { font-size: 0.62rem; font-weight: 700; opacity: 0.7; letter-spacing: 0.06em; margin-top: 2px; }
.cmp-chip { display: inline-block; padding: 0.25rem 0.7rem; border-radius: 999px;
            font-size: 0.78rem; font-weight: 700; margin: 0.2rem 0.3rem 0 0; }
.cmp-sec {
    background: var(--secondary-background-color, rgba(128, 128, 128, 0.08));
    border: 1px solid rgba(128, 128, 128, 0.22); border-radius: 14px;
    padding: 1.15rem 1.35rem; margin-bottom: 1rem;
}
.cmp-sh { font-size: 0.85rem; font-weight: 800; letter-spacing: 0.05em; margin: 0; }
.cmp-sub { font-size: 0.84rem; opacity: 0.72; margin: 0.2rem 0 0.85rem; }
.cmp-row { padding: 0.65rem 0; border-top: 1px solid rgba(128, 128, 128, 0.16); }
.cmp-row:first-of-type { border-top: none; padding-top: 0.2rem; }
.cmp-top { display: flex; align-items: center; gap: 0.55rem; flex-wrap: wrap; }
.cmp-name { font-size: 0.92rem; font-weight: 600; flex: 1 1 auto; }
.cmp-vals { font-size: 0.84rem; opacity: 0.85; }
.cmp-badge { font-size: 0.7rem; font-weight: 800; padding: 0.16rem 0.5rem;
             border-radius: 6px; letter-spacing: 0.03em; }
.cmp-why { font-size: 0.82rem; opacity: 0.75; margin: 0.28rem 0 0; line-height: 1.45; }
.cmp-fix { margin-top: 0.38rem; padding: 0.45rem 0.7rem;
           background: rgba(245, 158, 11, 0.14); border-left: 3px solid #f59e0b;
           border-radius: 6px; font-size: 0.83rem; }
.cmp-todo { background: rgba(245, 158, 11, 0.14); border-left: 3px solid #d97706;
            border-radius: 8px; padding: 0.55rem 0.8rem; margin-bottom: 0.45rem; font-size: 0.88rem; }
.cmp-item { padding: 0.35rem 0; border-top: 1px solid rgba(128, 128, 128, 0.14); font-size: 0.88rem; }
.cmp-item:first-of-type { border-top: none; }
.cmp-note { font-size: 0.82rem; opacity: 0.82; background: rgba(128, 128, 128, 0.1);
            padding: 0.45rem 0.7rem; border-radius: 8px; margin-bottom: 0.6rem; }
footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
    <h1>🔍 SEO Auditor &amp; Competitor Compare</h1>
    <p>Check a page's SEO health, or compare your page directly against a competitor</p>
</div>
""", unsafe_allow_html=True)

tab_audit, tab_cmp = st.tabs(["🔎 SEO Audit", "⚔️ Competitor Compare"])

# =====================================================================
#  TAB 1: SEO AUDIT
# =====================================================================
with tab_audit:
    with st.container():
        raw_urls = st.text_area(
            "Website URLs",
            placeholder="https://example.com\nhttps://example.com/blog/sample-post",
            height=115,
            help=HINT,
        )
        c1, c2, c3 = st.columns([1.2, 1.3, 1.5])
        with c1:
            mode_choice = st.selectbox(
                "Page type",
                options=["auto", "page", "blog"],
                format_func=lambda m: {
                    "auto": "Auto-detect (Page / Blog)",
                    "page": MODES["page"],
                    "blog": MODES["blog"],
                }[m],
            )
        with c2:
            keyword = st.text_input("Target keyword (optional)", placeholder="e.g. dubai company setup")
        with c3:
            show_fixes = st.checkbox("Show fix suggestions", value=True)
        run = st.button("Run SEO Audit", type="primary", use_container_width=True)

    if run:
        urls = parse_urls(raw_urls)
        if not urls:
            st.warning("Please enter at least one URL.")
            st.stop()
        if len(urls) > MAX_URLS:
            st.warning(f"Showing the first {MAX_URLS} URLs (max {MAX_URLS} per audit).")
            urls = urls[:MAX_URLS]

        def audit_one(u):
            m = "page" if mode_choice == "auto" else mode_choice
            res, err, meta = run_checks(u, keyword, mode=m)
            return {"url": u, "results": res, "error": err, "meta": meta}

        sites = []
        with st.status("Auditing websites...", expanded=False) as status:
            with ThreadPoolExecutor(max_workers=min(len(urls), 4)) as ex:
                futs = {ex.submit(audit_one, u): i for i, u in enumerate(urls)}
                ordered = [None] * len(urls)
                for fut in as_completed(futs):
                    idx = futs[fut]
                    ordered[idx] = fut.result()
                    status.update(label=f"Checked {sum(1 for x in ordered if x)} of {len(urls)} URLs...")
            sites = ordered
            mark_duplicates(sites)
            status.update(label="Audit complete!", state="complete")

        st.session_state["audit_sites"] = sites
        st.session_state["audit_show_fixes"] = show_fixes

    if "audit_sites" in st.session_state:
        sites = st.session_state["audit_sites"]
        fixes_on = st.session_state.get("audit_show_fixes", True)

        if len(sites) > 1:
            st.markdown('<div class="card"><div class="card-title">Overview</div>', unsafe_allow_html=True)
            cols = st.columns(len(sites))
            for col, s in zip(cols, sites):
                with col:
                    if s["error"]:
                        st.markdown(f"**{domain_of(s['url'])}**  \n❌ Error")
                    else:
                        pct = score_of(s["results"])
                        n = counts_of(s["results"])
                        st.metric(label=domain_of(s["url"]), value=f"{pct}/100",
                                  delta=f"{n['FAIL']} fail · {n['WARN']} warn")
            st.markdown("</div>", unsafe_allow_html=True)

        for s in sites:
            url = s["url"]
            if s["error"]:
                st.markdown(f"""
                <div class="card">
                    <div class="card-title">{url}</div>
                    <div style="color:#e11d48;font-weight:600;">❌ {s['error']}</div>
                </div>""", unsafe_allow_html=True)
                continue

            results = sorted(s["results"], key=lambda x: ORDER[x[0]])
            meta = s.get("meta") or {}
            pct = score_of(results)
            sc = score_color(pct)
            n = counts_of(results)
            mode_badge = MODES.get(meta.get("mode", "page"), "Page")

            pills_html = "".join(
                f'<span class="pill" style="background:{COL[k][1]};color:{COL[k][0]};">'
                f'{n[k]} {COL[k][3]}</span>'
                for k in ("FAIL", "WARN", "PASS")
            )

            left_col, right_col = st.columns([1, 3.2])
            with left_col:
                st.markdown(f"""
                <div class="card" style="text-align:center;">
                    <div class="score-big" style="color:{sc};">{pct}%</div>
                    <div class="score-sub">SEO Score · {mode_badge}</div>
                    <div style="margin-top:0.8rem;">{pills_html}</div>
                </div>""", unsafe_allow_html=True)

            with right_col:
                rows_html = []
                for status_k, msg in results:
                    fg, bg, _, tag = COL[status_k]
                    fix_html = ""
                    if fixes_on and status_k in ("FAIL", "WARN"):
                        fix_html = f'<div class="fix-box">💡 <strong>Fix:</strong> {get_solution(status_k, msg)}</div>'
                    rows_html.append(f"""
                    <div class="row">
                        <span class="tag" style="background:{bg};color:{fg};">{tag}</span>
                        <div style="flex:1;">
                            <div>{msg}</div>
                            {fix_html}
                        </div>
                    </div>""")
                title_txt = meta.get("title") or url
                st.markdown(f"""
                <div class="card">
                    <div class="card-title">{clean(title_txt)}</div>
                    <div class="meta-line">🔗 {meta.get("final_url", url)} · 📝 {meta.get("words", 0)} words · 🖼️ {meta.get("images", 0)} images</div>
                    <div style="margin-top:0.8rem;">{"".join(rows_html)}</div>
                </div>""", unsafe_allow_html=True)

        report_txt = build_bulk_report(sites) if len(sites) > 1 else build_report(
            sites[0]["url"], sites[0]["results"], mode=(sites[0].get("meta") or {}).get("mode")
        )
        d1, d2 = st.columns(2)
        with d1:
            st.download_button("⬇️ Download Report (.txt)", data=report_txt,
                               file_name="seo-audit-report.txt", mime="text/plain", use_container_width=True)
        with d2:
            st.download_button("⬇️ Download Raw Data (.json)",
                               data=json.dumps(sites, indent=2, default=str),
                               file_name="seo-audit-data.json", mime="application/json", use_container_width=True)

# =====================================================================
#  TAB 2: COMPETITOR COMPARE
# =====================================================================
with tab_cmp:
    c_u1, c_u2 = st.columns(2)
    with c_u1:
        you_url = st.text_input("Your page URL", placeholder="https://yoursite.com/page", key="cmp_you")
    with c_u2:
        comp_url = st.text_input("Competitor page URL", placeholder="https://competitor.com/ranking-page", key="cmp_comp")

    c_k1, c_k2 = st.columns([2, 1])
    with c_k1:
        cmp_kw = st.text_input("Target keyword (optional)", placeholder="e.g. dubai mainland company formation", key="cmp_kw")
    with c_k2:
        st.markdown("<div style='height:1.75rem;'></div>", unsafe_allow_html=True)
        cmp_go = st.button("⚔️ Compare Pages", type="primary", use_container_width=True, key="cmp_btn")

    if cmp_go:
        u1 = parse_urls(you_url)
        u2 = parse_urls(comp_url)
        if not u1 or not u2:
            st.warning("Please enter both your page URL and a competitor page URL.")
            st.stop()
        with st.status("Fetching and comparing both pages...", expanded=False) as st_box:
            try:
                with ThreadPoolExecutor(max_workers=2) as ex:
                    f1 = ex.submit(fetch_profile, u1[0])
                    f2 = ex.submit(fetch_profile, u2[0])
                    p_you = f1.result()
                    p_comp = f2.result()
                cmp_sections = compare_pages(p_you, p_comp, cmp_kw)
                st.session_state["cmp_data"] = {
                    "you_url": u1[0],
                    "comp_url": u2[0],
                    "sections": cmp_sections,
                }
                st_box.update(label="Comparison ready!", state="complete")
            except Exception as exc:
                st_box.update(label="Comparison failed", state="error")
                st.error(f"Could not compare pages: {exc}")

    if "cmp_data" in st.session_state:
        cd = st.session_state["cmp_data"]
        y_short = short_site(cd["you_url"])
        c_short = short_site(cd["comp_url"])
        sections = cd["sections"]

        badge_map = {
            "gap": ("GAP", "#ffe4e6", "#e11d48"),
            "todo": ("TO DO", "#fef3c7", "#d97706"),
            "ahead": ("AHEAD", "#d1fae5", "#059669"),
            "ok": ("MATCH", "#f1f5f9", "#475569"),
        }

        for sec in sections:
            kind = sec["kind"]
            if kind == "hero":
                pct = sec["pct"]
                ring_col = "#059669" if pct >= 80 else ("#d97706" if pct >= 50 else "#e11d48")
                chips_html = "".join(
                    f'<span class="cmp-chip" style="background:{bg};color:{fg};">{cnt} {lbl}</span>'
                    for lbl, cnt, fg, bg in sec["chips"]
                )
                st.markdown(f"""
                <div class="cmp-hero">
                    <div class="cmp-ring" style="background:conic-gradient({ring_col} {pct * 3.6}deg, rgba(128,128,128,0.2) 0deg);">
                        <div class="cmp-ring-inner">
                            <div class="cmp-num">{pct}%</div>
                            <div class="cmp-lbl">MATCH</div>
                        </div>
                    </div>
                    <div style="flex:1;min-width:240px;">
                        <div style="font-size:1rem;font-weight:700;">{sec['text']}</div>
                        <div style="margin-top:0.55rem;">{chips_html}</div>
                    </div>
                </div>""", unsafe_allow_html=True)

            elif kind == "list":
                if sec.get("plain"):
                    items_html = "".join(f'<div class="cmp-todo">{it}</div>' for it in sec["items"])
                else:
                    items_html = "".join(f'<div class="cmp-item">• {it}</div>' for it in sec["items"])
                st.markdown(f"""
                <div class="cmp-sec">
                    <div class="cmp-sh" style="color:{sec.get('accent', 'inherit')};">{sec['title']}</div>
                    <div class="cmp-sub">{sec['sub']}</div>
                    {items_html}
                </div>""", unsafe_allow_html=True)

            elif kind == "tier":
                note_html = f'<div class="cmp-note">💡 {sec["note"]}</div>' if sec.get("note") else ""
                rows_html = []
                for r in sec["rows"]:
                    b_lbl, b_bg, b_fg = badge_map.get(r["verdict"], ("OK", "#f1f5f9", "#475569"))
                    fix_html = f'<div class="cmp-fix">👉 {r["fix"]}</div>' if r.get("fix") else ""
                    rows_html.append(f"""
                    <div class="cmp-row">
                        <div class="cmp-top">
                            <span class="cmp-badge" style="background:{b_bg};color:{b_fg};">{b_lbl}</span>
                            <span class="cmp-name">{r['label']}</span>
                            <span class="cmp-vals"><strong>{y_short}:</strong> {r['you']} &nbsp;|&nbsp; <strong>{c_short}:</strong> {r['comp']}</span>
                        </div>
                        <div class="cmp-why">{r['why']}</div>
                        {fix_html}
                    </div>""")
                st.markdown(f"""
                <div class="cmp-sec">
                    <div class="cmp-sh" style="color:{sec['accent']};">{sec['title']}</div>
                    <div class="cmp-sub">{sec['sub']}</div>
                    {note_html}
                    {"".join(rows_html)}
                </div>""", unsafe_allow_html=True)

        cmp_report_txt = build_compare_report(cd["you_url"], cd["comp_url"], sections)
        st.download_button(
            "⬇️ Download Competitor Comparison Report (.txt)",
            data=cmp_report_txt,
            file_name="competitor-comparison-report.txt",
            mime="text/plain",
            use_container_width=True,
        )
