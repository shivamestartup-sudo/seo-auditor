import streamlit as st
import pandas as pd
from seo_auditor_core import run_checks, build_report, build_bulk_report, parse_urls, MAX_URLS, MODES

st.set_page_config(page_title="SEO Auditor", page_icon="🔎", layout="wide")
st.markdown("""
<style>
.stApp {background: #f0f7ff;}
.block-container {padding-top: 1.6rem; max-width: 1180px;}
.hero {background:linear-gradient(120deg,#075985,#0369a1); color:white; padding:25px 30px; border-radius:16px; margin-bottom:18px;}
.hero h1 {color:white; margin:0; font-size:2.1rem;}
.hero p {color:#e0f2fe; margin:7px 0 0 0;}
.metric {background:white; border:1px solid #bae6fd; border-radius:12px; padding:14px 16px;}
.issue {background:white; border:1px solid #dbeafe; border-radius:10px; padding:12px 15px; margin:7px 0;}
</style>
<div class="hero"><h1>SEO Auditor</h1><p>Bulk Website Audit • by Shivam Digital Marketer</p></div>
""", unsafe_allow_html=True)

st.subheader("Audit websites")
urls_raw = st.text_area("Website URLs (up to 5, one per line)", placeholder="https://example.com\nhttps://example.com/blog/article", height=105)
c1,c2 = st.columns([2,1])
with c1:
    keyword = st.text_input("Target keyword (optional)", placeholder="Enter primary keyword")
with c2:
    mode_label = st.selectbox("Page type", ["Service / website page", "Blog post"])
mode = "blog" if mode_label == "Blog post" else "page"
run = st.button("🔎 Run SEO Audit", type="primary", use_container_width=True)

if run:
    urls = parse_urls(urls_raw.strip())
    if not urls:
        st.error("Please enter at least one valid website URL.")
    elif len(urls) > MAX_URLS:
        st.error(f"You can audit up to {MAX_URLS} URLs at a time. You entered {len(urls)}.")
    else:
        sites=[]
        progress=st.progress(0, text="Starting audit...")
        for i,url in enumerate(urls,1):
            with st.spinner(f"Auditing {url} ({i}/{len(urls)})..."):
                results,error,meta=run_checks(url, keyword=keyword, mode=mode)
            sites.append({"url":url,"results":results,"error":error,"meta":meta})
            progress.progress(i/len(urls), text=f"Audited {i} of {len(urls)} websites")
        st.session_state["seo_sites"] = sites
        st.session_state["seo_keyword"] = keyword
        st.session_state["seo_mode"] = mode
        progress.empty()

sites=st.session_state.get("seo_sites", [])
if sites:
    st.divider()
    st.subheader("Audit overview")
    for site in sites:
        st.markdown(f"### {site['url']}")
        if site["error"]:
            st.error(site["error"])
            continue
        res=site["results"]
        counts={k:sum(1 for s,_ in res if s==k) for k in ("PASS","WARN","FAIL")}
        score=round(counts["PASS"]/len(res)*100) if res else 0
        m1,m2,m3,m4=st.columns(4)
        for col,label,value in [(m1,"SEO score",f"{score}/100"),(m2,"Passed",counts['PASS']),(m3,"Warnings",counts['WARN']),(m4,"Failed",counts['FAIL'])]:
            with col: st.markdown(f"<div class='metric'><small>{label}</small><h2 style='margin:4px 0'>{value}</h2></div>",unsafe_allow_html=True)
        tabs=st.tabs(["All checks","Critical issues","Warnings","Passed","Text report"])
        with tabs[0]:
            df=pd.DataFrame([{"Status":s,"Finding":m} for s,m in res])
            st.dataframe(df, use_container_width=True, hide_index=True)
        for tab,status in zip(tabs[1:4],["FAIL","WARN","PASS"]):
            with tab:
                items=[m for s,m in res if s==status]
                if not items: st.success("No items in this category.")
                for item in items:
                    st.markdown(f"<div class='issue'><b>{status}</b> · {item}</div>",unsafe_allow_html=True)
                    if status in ("FAIL","WARN"):
                        from seo_auditor_core import get_solution
                        st.caption("Suggested fix: "+get_solution(status,item))
        with tabs[4]:
            report=build_report(site["url"],res,mode=(site.get("meta") or {}).get("mode",st.session_state.get("seo_mode")))
            st.text_area("Copyable audit report",report,height=320,key="report_"+str(urls_raw.__hash__())+str(len(site['url'])))
            st.download_button("Download report (.txt)",report,file_name=f"seo-audit-{site['url'].split('//')[-1].replace('/','_')}.txt",mime="text/plain",key="dl_"+str(len(site['url']))+str(urls_raw.__hash__()))
    if len(sites)>1:
        bulk=build_bulk_report(sites)
        st.download_button("Download combined bulk report",bulk,file_name="seo-auditor-bulk-report.txt",mime="text/plain")
    if st.button("Clear results"):
        st.session_state.pop("seo_sites",None)
        st.rerun()

st.caption("Note: This tool checks publicly accessible pages. Some sites may block automated requests or return incomplete results.")
