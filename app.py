import streamlit as st
from concurrent.futures import ThreadPoolExecutor, as_completed

from seo_auditor_core import (
    COL,
    HINT,
    MAX_URLS,
    MODES,
    ORDER,
    build_bulk_report,
    build_report,
    counts_of,
    detect_mode,
    domain_of,
    get_solution,
    mark_duplicates,
    parse_urls,
    run_checks,
    score_color,
    score_of,
)

# =====================================================================
#  DESIGN SETTINGS: Ocean Blue & Warm Amber Palette
# =====================================================================
BG = "#f0f7ff"
CARD = "#ffffff"
HEADER_BG = "#0369a1"
HEADER_SUB = "#f59e0b"
ACCENT = "#0d9488"
ACCENT_HOVER = "#0f766e"
BTN_SOFT = "#e0f2fe"
TEXT = "#0f172a"
MUTED = "#475569"
BORDER = "#bae6fd"

st.set_page_config(page_title="SEO Auditor — Bulk Edition", layout="wide")

st.markdown(
    f"""
    <style>
    .stApp {{
        background-color: {BG};
        color: {TEXT};
    }}
    .block-container {{
        padding-top: 1.2rem;
        padding-bottom: 2rem;
        max-width: 1200px;
    }}
    .seo-header {{
        background-color: {HEADER_BG};
        padding: 18px 24px 16px 24px;
        border-radius: 8px 8px 0 0;
        color: #ffffff;
    }}
   .seo-header h1 {{
        margin: 0;
        font-size: 36px;
        font-weight: 700;
        color: #ffffff;
        line-height: 1.2;
    }}
    .seo-header p {{
        margin: 4px 0 0 2px;
        font-size: 17px;
        font-weight: 700;
        color: #e0f2fe;
    }}
    .seo-amber-bar {{
        background-color: {HEADER_SUB};
        height: 4px;
        border-radius: 0 0 8px 8px;
        margin-bottom: 16px;
    }}
    div[data-testid="stTextArea"] > div > div,
    div[data-testid="stTextArea"] textarea,
    div[data-testid="stTextInput"] > div > div,
    div[data-testid="stTextInput"] input {{
        background-color: {CARD} !important;
        color: {TEXT} !important;
        -webkit-text-fill-color: {TEXT} !important;
        caret-color: {HEADER_BG} !important;
    }}
    div[data-testid="stTextArea"] > div > div,
    div[data-testid="stTextInput"] > div > div {{
        border: 2px solid {BORDER} !important;
        border-radius: 6px !important;
    }}
    div[data-testid="stTextArea"] textarea::placeholder,
    div[data-testid="stTextInput"] input::placeholder {{
        color: {MUTED} !important;
        -webkit-text-fill-color: {MUTED} !important;
        opacity: 1 !important;
    }}
    .seo-card {{
        background-color: {CARD};
        border: 2px solid {BORDER};
        border-radius: 8px;
        padding: 16px;
    }}
    .seo-score-title {{
        text-align: center;
        color: {HEADER_BG};
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 0.4px;
    }}
    .seo-ring-wrap {{
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        margin: 8px auto 6px auto;
    }}
    .seo-ring {{
        width: 148px;
        height: 148px;
        border-radius: 50%;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
    }}
    .seo-ring-inner {{
        width: 120px;
        height: 120px;
        border-radius: 50%;
        background-color: {CARD};
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
    }}
    .seo-count-row {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 7px 12px;
        border-radius: 6px;
        margin-top: 6px;
        font-weight: 700;
    }}
    .seo-snap {{
        background-color: {BTN_SOFT};
        border: 1px solid {BORDER};
        border-left: 7px solid {HEADER_BG};
        border-radius: 6px;
        padding: 12px 14px;
        margin-bottom: 12px;
    }}
    .seo-item {{
        background-color: {CARD};
        border-radius: 6px;
        padding: 12px 14px;
        margin-bottom: 8px;
    }}
    .seo-badge {{
        display: inline-block;
        padding: 3px 8px;
        border-radius: 4px;
        font-size: 12px;
        font-weight: 700;
        margin-right: 10px;
    }}
    .seo-sol {{
        background-color: #f0fdf4;
        border: 1px solid #86efac;
        border-radius: 6px;
        padding: 10px 12px;
        margin-top: 8px;
        color: #14532d;
        font-size: 13px;
    }}
    div[data-testid="stButton"] > button[kind="primary"] {{
        background-color: {ACCENT};
        border: none;
        color: #ffffff;
        font-weight: 700;
    }}
    div[data-testid="stButton"] > button[kind="primary"]:hover {{
        background-color: {ACCENT_HOVER};
        color: #ffffff;
    }}
    div[data-testid="stButton"] > button[kind="secondary"] {{
        background-color: {BTN_SOFT};
        border: 1px solid {BORDER};
        color: {HEADER_BG};
        font-weight: 700;
    }}
    div[data-testid="stButton"] > button[kind="secondary"]:hover {{
        background-color: #bae6fd;
        color: {HEADER_BG};
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------- Session state ----------
if "sites" not in st.session_state:
    st.session_state.sites = []
if "view" not in st.session_state:
    st.session_state.view = None
if "filter" not in st.session_state:
    st.session_state.filter = "ALL"
if "trimmed" not in st.session_state:
    st.session_state.trimmed = False
if "mode" not in st.session_state:
    st.session_state.mode = "page"
if "url_input" not in st.session_state:
    st.session_state.url_input = ""
if "kw_input" not in st.session_state:
    st.session_state.kw_input = ""
if "report_text" not in st.session_state:
    st.session_state.report_text = ""
if "report_title" not in st.session_state:
    st.session_state.report_title = ""


def clear_inputs():
    st.session_state.url_input = ""
    st.session_state.kw_input = ""


def run_bulk_audit(urls, keyword, mode):
    out = [None] * len(urls)
    progress = st.progress(0, text=f"Analyzing 0 of {len(urls)} done...")
    done = 0
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(run_checks, u, keyword, mode): i for i, u in enumerate(urls)}
        for f in as_completed(futs):
            i = futs[f]
            try:
                results, error, meta = f.result()
            except Exception as e:
                results, error, meta = [], f"Unexpected error: {e}", {}
            out[i] = {"url": urls[i], "results": results, "error": error, "meta": meta}
            done += 1
            progress.progress(done / len(urls), text=f"Analyzing... {done} of {len(urls)} done")
    mark_duplicates(out)
    progress.empty()
    return out


def render_ring(pct):
    if pct is None:
        bg_ring = "#e0f2fe"
        num_txt = "--"
        num_col = "#94a3b8"
        sub_html = ""
    else:
        col = score_color(pct)
        deg = min(pct, 99.99) * 3.6
        bg_ring = f"conic-gradient({col} {deg}deg, #e0f2fe 0deg)"
        num_txt = str(pct)
        num_col = col
        sub_html = f'<div style="font-size:12px;font-weight:700;color:{MUTED};">out of 100</div>'

    st.markdown(
        f"""
        <div class="seo-ring-wrap">
            <div class="seo-ring" style="background:{bg_ring};">
                <div class="seo-ring-inner">
                    <div style="font-size:40px;font-weight:700;color:{num_col};line-height:1.05;">{num_txt}</div>
                    {sub_html}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_counts(totals):
    for key in ("FAIL", "WARN", "PASS"):
        main, light, bdr, label = COL[key]
        val = totals.get(key, 0)
        st.markdown(
            f"""
            <div class="seo-count-row" style="background:{light};border:1px solid {bdr};color:{main};">
                <span style="font-size:13px;">{label}</span>
                <span style="font-size:15px;">{val}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ---------- Header ----------
st.markdown(
    """
    <div class="seo-header">
        <h1>SEO Auditor</h1>
        <p>Bulk Website Audit &bull; by Shivam Digital Marketer</p>
    </div>
    <div class="seo-amber-bar"></div>
    """,
    unsafe_allow_html=True,
)

# ---------- Input Card ----------
in_left, in_right = st.columns([5, 1], vertical_alignment="top")
with in_left:
    st.text_area(
        "Website URLs",
        key="url_input",
        height=92,
        placeholder=HINT,
        label_visibility="collapsed",
    )
with in_right:
    analyze_clicked = st.button("Analyze", type="primary", use_container_width=True)
    st.button("Clear", type="secondary", on_click=clear_inputs, use_container_width=True)

# ---------- Audit Type ----------
m1, m2, m3, _ = st.columns([1.2, 1.8, 1.2, 5.8], vertical_alignment="center")
with m1:
    st.markdown(f"<span style='color:{HEADER_BG};font-weight:700;font-size:14px;'>Audit Type:</span>", unsafe_allow_html=True)
with m2:
    if st.button(
        "Service / Website Page",
        type="primary" if st.session_state.mode == "page" else "secondary",
        use_container_width=True,
    ):
        st.session_state.mode = "page"
        st.rerun()
with m3:
    if st.button(
        "Blog Post",
        type="primary" if st.session_state.mode == "blog" else "secondary",
        use_container_width=True,
    ):
        st.session_state.mode = "blog"
        st.rerun()

hint_txt = (
    "Full audit, including robots.txt and sitemap.xml"
    if st.session_state.mode == "page"
    else "Skips robots.txt & sitemap (site-wide). Adds author, date, Article schema and link checks"
)
st.caption(hint_txt)

# ---------- Optional Target Keyword ----------
k1, k2, k3 = st.columns([1.5, 2.5, 6.0], vertical_alignment="center")
with k1:
    st.markdown(f"<span style='color:{HEADER_BG};font-weight:700;font-size:14px;'>Target Keyword:</span>", unsafe_allow_html=True)
with k2:
    st.text_input("Target Keyword", key="kw_input", label_visibility="collapsed")
with k3:
    st.caption("Optional — checks title, H1, meta description, URL & first 100 words")

# ---------- Start Audit ----------
if analyze_clicked:
    urls = parse_urls(st.session_state.url_input)
    if not urls:
        st.session_state.sites = []
        st.session_state.view = None
        st.warning("Please enter at least one website URL")
    else:
        st.session_state.trimmed = len(urls) > MAX_URLS
        urls = urls[:MAX_URLS]
        mode = st.session_state.mode
        if mode == "page" and all(detect_mode(u, mode) == "blog" for u in urls):
            mode = "blog"
            st.session_state.mode = "blog"
        out = run_bulk_audit(urls, st.session_state.kw_input.strip(), mode)
        st.session_state.sites = out
        st.session_state.filter = "ALL"
        st.session_state.view = 0 if len(out) == 1 else None
        st.session_state.report_text = ""
        st.rerun()

st.write("")

# ---------- Body (Left Score Card + Right Results) ----------
left_col, right_col = st.columns([1.15, 3.0], gap="large")

sites = st.session_state.sites
view = st.session_state.view

with left_col:
    if not sites:
        pct, sub_txt, title_txt, totals = None, "", "SEO SCORE", {}
    elif view is None:
        ok = [s for s in sites if not s["error"]]
        pct = round(sum(score_of(s["results"]) for s in ok) / len(ok)) if ok else None
        sub_txt = f'{len(sites)} website{"s" if len(sites) != 1 else ""} audited'
        title_txt = "AVERAGE SCORE"
        totals = {"FAIL": 0, "WARN": 0, "PASS": 0}
        for s in ok:
            for k, v in counts_of(s["results"]).items():
                totals[k] += v
    else:
        s = sites[view]
        title_txt = "SEO SCORE"
        final = (s.get("meta") or {}).get("final_url", "")
        sub_txt = f"{s['url']} &rarr; {final}" if (final and final.rstrip("/") != s["url"].rstrip("/")) else s["url"]
        pct = None if s["error"] else score_of(s["results"])
        totals = {} if s["error"] else counts_of(s["results"])

    if pct is None:
        bg_ring, num_txt, num_col, sub_html = "#e0f2fe", "--", "#94a3b8", ""
    else:
        col = score_color(pct)
        deg = min(pct, 99.99) * 3.6
        bg_ring = f"conic-gradient({col} {deg}deg, #e0f2fe 0deg)"
        num_txt, num_col = str(pct), col
        sub_html = f'<div style="font-size:12px;font-weight:700;color:{MUTED};">out of 100</div>'

    rows_html = "".join(
        f'<div class="seo-count-row" style="background:{COL[k][1]};border:1px solid {COL[k][2]};color:{COL[k][0]};">'
        f'<span style="font-size:13px;">{COL[k][3]}</span><span style="font-size:15px;">{totals.get(k, 0)}</span></div>'
        for k in ("FAIL", "WARN", "PASS")
    )

    st.markdown(
        f'<div class="seo-card">'
        f'<div class="seo-score-title">{title_txt}</div>'
        f'<div class="seo-ring-wrap"><div class="seo-ring" style="background:{bg_ring};">'
        f'<div class="seo-ring-inner"><div style="font-size:40px;font-weight:700;color:{num_col};line-height:1.05;">{num_txt}</div>{sub_html}</div>'
        f'</div></div>'
        f'<div style="text-align:center;color:{MUTED};font-size:12px;margin-bottom:10px;word-break:break-word;">{sub_txt}</div>'
        f'{rows_html}</div>',
        unsafe_allow_html=True,
    )

    st.write("")
    if st.button("Copy Report", type="secondary", use_container_width=True):
        if not sites:
            st.toast("Run a check first")
        elif view is None:
            st.session_state.report_text = build_bulk_report(sites)
            st.session_state.report_title = "Bulk SEO Audit Report"
            st.toast("Bulk report ready below")
        else:
            s = sites[view]
            if s["error"]:
                st.toast("Nothing to copy")
            else:
                st.session_state.report_text = build_report(
                    s["url"], s["results"], mode=(s.get("meta") or {}).get("mode")
                )
                st.session_state.report_title = f"Report — {domain_of(s['url'])}"
                st.toast("Report ready below")

    if st.button("Copy All Reports", type="primary", use_container_width=True):
        if not sites:
            st.toast("Run a check first")
        else:
            st.session_state.report_text = build_bulk_report(sites)
            st.session_state.report_title = "Bulk SEO Audit Report"
            st.toast("All reports ready below")
        else:
            s = sites[view]
            if s["error"]:
                st.toast("Nothing to copy")
            else:
                st.session_state.report_text = build_report(
                    s["url"], s["results"], mode=(s.get("meta") or {}).get("mode")
                )
                st.session_state.report_title = f"Report — {domain_of(s['url'])}"
                st.toast("Report ready below")

    if st.button("Copy All Reports", type="primary", use_container_width=True):
        if not sites:
            st.toast("Run a check first")
        else:
            st.session_state.report_text = build_bulk_report(sites)
            st.session_state.report_title = "Bulk SEO Audit Report"
            st.toast("All reports ready below")

    st.markdown("</div>", unsafe_allow_html=True)

with right_col:
    if not sites:
        st.markdown(
            f"""
            <div class="seo-card" style="text-align:center;padding:48px 20px;margin-top:18px;">
                <span style="color:{MUTED};font-size:16px;font-weight:700;">
                    Add website URLs above and hit Analyze to view SEO report &amp; solutions
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        tab_specs = [("ov", "Overview")]
        for i, s in enumerate(sites):
            d = domain_of(s["url"])
            d = d if len(d) <= 18 else d[:17] + "\u2026"
            tab_specs.append((i, f"{d}  {'!' if s['error'] else score_of(s['results'])}"))

        t_cols = st.columns(len(tab_specs))
        for idx, (key, label) in enumerate(tab_specs):
            is_active = (key == "ov" and view is None) or (key == view)
            with t_cols[idx]:
                if st.button(label, key=f"tab_{key}", type="primary" if is_active else "secondary", use_container_width=True):
                    st.session_state.view = None if key == "ov" else key
                    st.session_state.filter = "ALL"
                    st.rerun()

        if view is None:
            if st.session_state.trimmed:
                st.markdown(
                    f"<div style='color:{COL['WARN'][0]};font-weight:700;font-size:13px;margin:8px 0;'>"
                    f"Only the first {MAX_URLS} URLs were audited.</div>",
                    unsafe_allow_html=True,
                )
            for i, s in enumerate(sites):
                err = s["error"]
                pct = None if err else score_of(s["results"])
                color = COL["FAIL"][0] if err else score_color(pct)
                if err:
                    detail = err
                else:
                    n = counts_of(s["results"])
                    prefix = "Blog post &bull; " if (s.get("meta") or {}).get("mode") == "blog" else ""
                    detail = prefix + f"{n['FAIL']} failed &bull; {n['WARN']} warnings &bull; {n['PASS']} passed"

                c_left, c_right = st.columns([6, 1.4], vertical_alignment="center")
                with c_left:
                    st.markdown(
                        f"""
                        <div class="seo-item" style="border:2px solid {BORDER};border-left:8px solid {color};margin-top:6px;">
                            <div style="font-size:17px;font-weight:700;color:{TEXT};">{domain_of(s['url'])}</div>
                            <div style="font-size:13px;font-weight:700;color:{MUTED};margin-top:3px;">{detail}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with c_right:
                    st.markdown(
                        f"""
                        <div style="text-align:center;">
                            <div style="font-size:28px;font-weight:700;color:{color};line-height:1.1;">
                                {'--' if err else pct}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    if st.button("View details \u203a", key=f"open_{i}", type="secondary", use_container_width=True):
                        st.session_state.view = i
                        st.session_state.filter = "ALL"
                        st.rerun()
        else:
            site = sites[view]
            if site["error"]:
                st.markdown(
                    f"""
                    <div class="seo-card" style="text-align:center;padding:44px 20px;margin-top:8px;">
                        <span style="color:{MUTED};font-size:15px;font-weight:700;">{site['error']}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                f_cols = st.columns([1, 1.1, 1.3, 1.1, 4.5])
                for idx, (fkey, flabel) in enumerate(
                    (("ALL", "All"), ("FAIL", "Failed"), ("WARN", "Warnings"), ("PASS", "Passed"))
                ):
                    with f_cols[idx]:
                        if st.button(
                            flabel,
                            key=f"flt_{fkey}",
                            type="primary" if st.session_state.filter == fkey else "secondary",
                            use_container_width=True,
                        ):
                            st.session_state.filter = fkey
                            st.rerun()

                meta = site.get("meta") or {}
                words_n = meta.get("words", 0)
                read = f" (~{max(1, round(words_n / 200))} min read)" if meta.get("mode") == "blog" else ""
                snap_rows = [
                    ("URL", meta.get("final_url") or site["url"]),
                    ("Audit type", MODES.get(meta.get("mode"), MODES["page"])),
                    ("Title", meta.get("title") or "(none)"),
                    ("H1", meta.get("h1") or "(none)"),
                    ("Meta description", meta.get("desc") or "(missing)"),
                    ("Content", f"{words_n} words{read}, {meta.get('images', 0)} image{'s' if meta.get('images', 0) != 1 else ''}"),
                ]
                rows_html = "".join(
                    f"<div style='margin-top:2px;font-size:13px;'>"
                    f"<strong style='color:{MUTED};display:inline-block;width:130px;'>{k}:</strong>"
                    f"<span style='color:{TEXT};'>{v}</span></div>"
                    for k, v in snap_rows
                )
                st.markdown(
                    f"""
                    <div class="seo-snap">
                        <div style="font-size:11px;font-weight:700;color:{HEADER_BG};margin-bottom:4px;">AUDITED PAGE</div>
                        {rows_html}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                items = sorted(site["results"], key=lambda x: ORDER[x[0]])
                if st.session_state.filter != "ALL":
                    items = [i for i in items if i[0] == st.session_state.filter]

                if not items:
                    st.info("Nothing in this category")
                else:
                    for r_idx, (status, msg) in enumerate(items):
                        main, light, bdr, label = COL[status]
                        if status in ("FAIL", "WARN"):
                            row_l, row_r = st.columns([6.5, 1.3], vertical_alignment="center")
                            with row_l:
                                st.markdown(
                                    f"""
                                    <div class="seo-item" style="border:1px solid {bdr};border-left:7px solid {main};">
                                        <span class="seo-badge" style="background:{light};color:{main};">{label}</span>
                                        <span style="font-size:14px;color:{TEXT};">{msg}</span>
                                    </div>
                                    """,
                                    unsafe_allow_html=True,
                                )
                            with row_r:
                                show_sol = st.button(
                                    "Solution",
                                    key=f"sol_{view}_{st.session_state.filter}_{r_idx}",
                                    type="secondary",
                                    use_container_width=True,
                                )
                            if show_sol:
                                st.markdown(
                                    f"""
                                    <div class="seo-sol">
                                        <strong>Solution:</strong> {get_solution(status, msg)}
                                    </div>
                                    """,
                                    unsafe_allow_html=True,
                                )
                        else:
                            st.markdown(
                                f"""
                                <div class="seo-item" style="border:1px solid {bdr};border-left:7px solid {main};">
                                    <span class="seo-badge" style="background:{light};color:{main};">{label}</span>
                                    <span style="font-size:14px;color:{TEXT};">{msg}</span>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )

if st.session_state.report_text:
    st.divider()
    st.subheader(st.session_state.report_title or "Audit Report")
    st.code(st.session_state.report_text, language="text")
