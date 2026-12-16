"""SEO Auditor Web App - Streamlit conversion using the original desktop audit engine."""
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import unquote, urljoin, urlparse
import requests
from bs4 import BeautifulSoup
import streamlit as st

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

def clean(text):
    return " ".join(text.split())


def head_status(url, timeout=6):
    """Returns (status_code, content_length). status None = could not connect."""
    r = None
    try:
        r = requests.head(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
    except requests.RequestException:
        pass
    # Retry once with GET and a longer timeout, so slow or HEAD-refusing servers
    # are not reported as broken by mistake.
    if r is None or r.status_code in (403, 405, 501) or r.status_code >= 500:
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout * 2, stream=True)
            r.close()
        except requests.RequestException:
            return None, None
    size = r.headers.get("Content-Length", "")
    return r.status_code, (int(size) if size.isdigit() else None)


def short_url(u, n=55):
    u = u.replace("https://", "").replace("http://", "")
    return u if len(u) <= n else u[: n - 1] + "\u2026"


def get_solution(status, msg):
    """Returns a practical SEO fix for a given check message."""
    low = msg.lower()
    if "could not be verified" in low:
        return ("Open these links in a browser. If they load, ignore this warning (the server was slow or blocks "
                "automated checks). If they fail, update or remove them.")
    if "short for a blog post" in low:
        return ("Add real depth: examples, steps, data, FAQs. Aim for 800+ words that fully answer what the "
                "reader searched for.")
    if "article/blogposting schema" in low:
        return ("Add Article or BlogPosting JSON-LD (headline, author, datePublished, image). Most SEO plugins "
                "can generate it for you.")
    if "no author found" in low:
        return ("Show a visible author name (with a short bio or link) and add author markup. It builds trust "
                "(E-E-A-T).")
    if "no publish date" in low:
        return "Show the publish date (and a last-updated date) on the post and include datePublished in the schema."
    if "url slug could be cleaner" in low:
        return ("Use a short, lowercase, hyphenated slug without query strings or underscores, for example "
                "/blog/mainland-company-setup-guide.")
    if "add 3+ links" in low:
        return ("Link to 3 or more related posts or service pages with descriptive anchor text. It spreads "
                "authority and keeps readers on your site.")
    if "no external links" in low:
        return "Cite 1-2 trusted sources (studies, official sites) with external links to build credibility."
    if "long posts need 2+ sections" in low:
        return "Split the post into clear sections with H2 headings (and H3 for sub-points) so readers and Google can scan it."
    if "redirected to the homepage" in low:
        return ("Open the page in a browser. If it also lands on the homepage, fix the redirect (or the page URL) "
                "so it stays on its own page. If it opens fine in a browser, the site may be blocking bots.")
    if "redirected to a different page" in low:
        return ("Audit and link to the final URL directly, or confirm the redirect is intended "
                "(for example a language or trailing-slash redirect).")
    if "contains '#" in low:
        return ("Servers ignore everything after '#'. Use the page's real URL "
                "(for example /services/ instead of /#services).")
    if "same title as the homepage" in low:
        return ("Write a unique <title> (30-60 characters) for this page that names its own topic, "
                "for example 'Mainland Company Setup in Dubai | Brand'. Do not reuse the homepage title.")
    if "same meta description as the homepage" in low:
        return "Write a unique meta description (70-155 characters) that summarizes this specific page."
    if "same title and meta description as the homepage" in low:
        return ("Give this page its own unique title and meta description. If the site is built with JavaScript "
                "(React, Vue, Wix and similar), enable server-side rendering or prerendering so crawlers see each page's own tags.")
    if "status code" in low and "200" not in low:
        return "Check server logs, routing, or permissions so the page returns HTTP 200 OK instead of an error or unexpected status."
    if "not using https" in low:
        return "Install a valid SSL/TLS certificate on your server/CDN and redirect all HTTP traffic to HTTPS."
    if "redirect chain" in low:
        return "Update internal links and menus to point straight to the final URL instead of chaining multiple redirects."
    if "server response" in low:
        return "Enable server/page caching, use a CDN, optimize database queries, or upgrade hosting resources to keep response under 1s."
    if "html document is heavy" in low or "html size" in low:
        return "Remove bloated inline scripts/styles, trim unused DOM elements, and enable Gzip/Brotli compression."
    if "title tag is missing" in low:
        return "Add a clear, unique <title> tag (30-60 characters) describing the page topic and primary keyword."
    if "title is too long" in low:
        return "Shorten the <title> tag to under 60 characters so search results don't truncate important words."
    if "title is too short" in low:
        return "Expand the <title> tag to 30-60 characters with clear context and your main topic/brand."
    if "meta description is missing" in low:
        return 'Add a compelling <meta name="description"> (70-155 characters) summarizing what users will get on the page.'
    if "meta description is too long" in low:
        return "Trim the meta description to around 155 characters or fewer so it displays cleanly on search snippets."
    if "meta description is too short" in low:
        return "Add a bit more value and clarity to the meta description (aim for 70-155 characters) to improve click-through rate."
    if "h1 heading is missing" in low:
        return "Add one clear <h1> tag representing the main headline of the page."
    if "multiple h1 tags" in low:
        return "Keep only one primary <h1> tag on the page and convert extra headings to <h2> or <h3>."
    if "no h2 headings" in low:
        return "Break long content into logical sections using <h2> subheadings for better readability and structure."
    if "heading levels are skipped" in low:
        return "Follow sequential heading order (H1 -> H2 -> H3) without jumping levels unnecessarily."
    if "canonical tag is missing" in low:
        return 'Add <link rel="canonical" href="..."> pointing to the preferred version of the page to avoid duplicate content.'
    if "noindex" in low:
        return "Remove 'noindex' from the meta robots tag (or HTTP header) if this page should appear in search results."
    if "viewport tag is missing" in low:
        return 'Add <meta name="viewport" content="width=device-width, initial-scale=1"> so the page scales properly on mobile.'
    if "language attribute is missing" in low:
        return 'Add a lang attribute to the <html> tag, for example <html lang="en">.'
    if "no images found" in low:
        return "Add relevant images or visuals where helpful to break up text and improve user engagement."
    if "missing alt text" in low:
        return "Add descriptive alt text to every <img> tag explaining what the image shows for accessibility and image SEO."
    if "older formats" in low:
        return "Convert heavy JPG/PNG/GIF images to WebP or AVIF format for faster loading without losing visual quality."
    if "thin content" in low:
        return "Expand the page with helpful, original content (300+ words) that thoroughly answers user intent."
    if "no internal links" in low:
        return "Add contextual internal links to related pages on your site to help users and crawlers discover content."
    if "open graph tags" in low:
        return "Add og:title, og:description, and og:image meta tags so links look crisp when shared on social media."
    if "no schema markup" in low:
        return "Add relevant JSON-LD structured data (such as Article, Organization, FAQ, or Product) to help search engines understand the page."
    if "robots.txt not found" in low:
        return "Create a /robots.txt file at the root of your domain allowing crawlers and referencing your sitemap URL."
    if "blocks all crawlers" in low:
        return "Update robots.txt to remove 'Disallow: /' for search engine bots you want indexed."
    if "xml sitemap not found" in low:
        return "Generate an XML sitemap (e.g., /sitemap.xml) and submit it in Google Search Console and robots.txt."
    if "broken link" in low:
        return "Fix or replace the broken URLs (404/410/5xx/unreachable) with working links or remove outdated links."
    if "heavy images" in low:
        return "Compress large image files (aim under 300 KB) and resize them to the actual display dimensions needed."
    if "target keyword" in low and "missing" in low:
        return "Naturally include the target keyword where relevant-without keyword stuffing-so topic relevance is clear."
    if "duplicate title" in low:
        return "Write a distinct, page-specific <title> for each URL so pages don't compete against each other."
    if "duplicate meta description" in low:
        return "Write a unique meta description tailored to each page's specific content."
    return "Review this check on the page and update your HTML, server config, or content to follow SEO best practices."


MODES = {"page": "Service / website page", "blog": "Blog post"}
ARTICLE_TYPES = {"Article", "BlogPosting", "NewsArticle", "TechArticle"}


def detect_mode(url, fallback_mode="page"):
    """Detects 'blog' for /blog or /blogs paths, and 'page' otherwise."""
    segments = [seg.lower() for seg in urlparse(url).path.split("/") if seg]
    if any(seg in ("blog", "blogs") for seg in segments):
        return "blog"
    return "page" if fallback_mode in ("page", "blog") else "page"


def blog_signals(soup):
    """Returns (schema_types, has_author, has_publish_date) read from JSON-LD and meta/HTML tags."""
    import json
    types, flags = set(), {"author": False, "date": False}

    def walk(node):
        if isinstance(node, list):
            for n in node:
                walk(n)
        elif isinstance(node, dict):
            ty = node.get("@type")
            for x in (ty if isinstance(ty, list) else [ty]):
                if isinstance(x, str):
                    types.add(x)
            if node.get("author"):
                flags["author"] = True
            if node.get("datePublished"):
                flags["date"] = True
            for v in node.values():
                if isinstance(v, (dict, list)):
                    walk(v)

    for sc in soup.find_all("script", type="application/ld+json"):
        try:
            walk(json.loads(sc.string or sc.get_text() or ""))
        except ValueError:
            pass
    if (soup.find("meta", attrs={"name": "author"}) or soup.find(attrs={"rel": "author"})
            or soup.find(class_=re.compile("author|byline", re.I))):
        flags["author"] = True
    if soup.find("meta", attrs={"property": "article:published_time"}) or soup.find("time", attrs={"datetime": True}):
        flags["date"] = True
    return types, flags["author"], flags["date"]


def run_checks(url, keyword="", mode="page"):
    """Returns (results, error, meta). results = list of (status, message)."""
    mode = detect_mode(url, mode)
    results = []
    kw = keyword.strip().lower()

    def add(status, msg):
        results.append((status, msg))

    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
    except requests.RequestException as e:
        return [], f"Could not load the page: {e}", {}

    soup = BeautifulSoup(r.text, "html.parser")
    final = r.url
    pu = urlparse(final)
    root = f"{pu.scheme}://{pu.netloc}"

    # ---- Status, HTTPS, redirects ----
    if r.status_code == 200:
        add("PASS", "Status code 200 OK")
    else:
        add("FAIL", f"Page returned status code {r.status_code} (expected 200)")
    if final.startswith("https://"):
        add("PASS", "Site uses HTTPS")
    else:
        add("FAIL", "Site is not using HTTPS")
    # ---- Did the audit land on the page that was requested? ----
    def norm(pr):
        return pr.netloc.lower().replace("www.", ""), (pr.path.rstrip("/") or "/")
    req = urlparse(url)
    if req.fragment:
        add("WARN", f"The link contains '#{req.fragment}'. Servers ignore everything after '#', "
                    f"so this audit is for {url.split('#')[0]}")
    if norm(req)[1] != "/" and norm(pu)[1] == "/":
        add("FAIL", f"The requested page redirected to the homepage ({final}), "
                    "so this audit reflects the homepage, not the page you entered")
    elif norm(req) != norm(pu):
        add("WARN", f"The requested URL redirected to a different page: {final}. This audit is for the final URL")
    hops = len(r.history)
    if hops <= 1:
        add("PASS", "No redirect chain on the page URL" if hops == 0 else "Single redirect to the final URL (fine)")
    else:
        add("WARN", f"Redirect chain with {hops} hops, link directly to the final URL")

    # ---- Speed basics ----
    secs = r.elapsed.total_seconds()
    if secs <= 1.0:
        add("PASS", f"Fast server response ({secs:.2f}s)")
    elif secs <= 2.5:
        add("WARN", f"Server response is slow ({secs:.2f}s, aim for under 1s)")
    else:
        add("FAIL", f"Server response is very slow ({secs:.2f}s, aim for under 1s)")
    kb = len(r.content) / 1024
    if kb > 500:
        add("WARN", f"HTML document is heavy ({kb:.0f} KB, aim for under 500 KB)")
    else:
        add("PASS", f"HTML size is fine ({kb:.0f} KB)")

    # ---- Title ----
    title = clean(soup.title.get_text()) if soup.title else ""
    if not title:
        add("FAIL", "Title tag is missing")
    elif len(title) > 60:
        add("WARN", f"Title is too long ({len(title)} chars, keep it under 60): {title}")
    elif len(title) < 30:
        add("WARN", f"Title is too short ({len(title)} chars, 30-60 is ideal): {title}")
    else:
        add("PASS", f"Title length is good ({len(title)} chars): {title}")

    # ---- Meta description ----
    md = soup.find("meta", attrs={"name": "description"})
    desc = clean(md.get("content", "")) if md else ""
    if not desc:
        add("FAIL", "Meta description is missing")
    elif len(desc) > 160:
        add("WARN", f"Meta description is too long ({len(desc)} chars, keep it under 155)")
    elif len(desc) < 70:
        add("WARN", f"Meta description is too short ({len(desc)} chars, 70-155 is ideal)")
    else:
        add("PASS", f"Meta description length is good ({len(desc)} chars)")
    if mode == "page" and norm(pu)[1] != "/":
        try:
            hr = requests.get(root + "/", headers=HEADERS, timeout=10)
            hs = BeautifulSoup(hr.text, "html.parser")
            h_title = clean(hs.title.get_text()) if hs.title else ""
            hm = hs.find("meta", attrs={"name": "description"})
            h_desc = clean(hm.get("content", "")) if hm else ""
            same_t = bool(title) and title == h_title
            same_d = bool(desc) and desc == h_desc
            if same_t and same_d:
                add("WARN", "This page has the same title and meta description as the homepage. Either the page "
                            "is missing its own SEO tags, or the site loads its content with JavaScript, which "
                            "this tool cannot run (so it only sees the homepage template)")
            else:
                if same_t:
                    add("WARN", f"This page uses the same title as the homepage (\"{title}\"), every page needs its own title")
                if same_d:
                    add("WARN", "This page uses the same meta description as the homepage, every page needs its own")
                if not same_t and not same_d:
                    add("PASS", "Title and meta description are different from the homepage")
        except requests.RequestException:
            pass

    # ---- Headings ----
    h1s = soup.find_all("h1")
    if not h1s:
        add("FAIL", "H1 heading is missing")
    elif len(h1s) > 1:
        add("WARN", f"Multiple H1 tags found ({len(h1s)}), use only one")
    else:
        add("PASS", "Single H1 found: " + clean(h1s[0].get_text(" "))[:70])
    h2 = len(soup.find_all("h2"))
    if h2 == 0:
        add("WARN", "No H2 headings found, break the content into sections")
    elif mode == "blog" and h2 < 2:
        add("WARN", f"Only {h2} H2 heading, long posts need 2+ sections")
    else:
        add("PASS", f"{h2} H2 headings found")
    levels = [int(h.name[1]) for h in soup.find_all(re.compile(r"^h[1-6]$"))]
    skips = [(a, b) for a, b in zip(levels, levels[1:]) if b - a > 1]
    if skips:
        add("WARN", f"Heading levels are skipped {len(skips)} time(s), e.g. H{skips[0][0]} to H{skips[0][1]}")
    elif levels:
        add("PASS", "Heading hierarchy is in order")

    # ---- Canonical, robots meta, viewport, lang ----
    canon = soup.find("link", rel="canonical")
    if canon and canon.get("href"):
        add("PASS", "Canonical URL set: " + canon["href"])
    else:
        add("WARN", "Canonical tag is missing")
    robots = soup.find("meta", attrs={"name": "robots"})
    if robots and "noindex" in robots.get("content", "").lower():
        add("FAIL", "Page is set to 'noindex', search engines will not index it")
    else:
        add("PASS", "Page is indexable (no 'noindex' tag)")
    if soup.find("meta", attrs={"name": "viewport"}):
        add("PASS", "Viewport tag present (mobile friendly)")
    else:
        add("FAIL", "Viewport tag is missing")
    html_tag = soup.find("html")
    if html_tag and html_tag.get("lang"):
        add("PASS", "Language attribute set: " + html_tag["lang"])
    else:
        add("WARN", "Language attribute is missing on the <html> tag")

    # ---- Images: alt text, format, size ----
    imgs = soup.find_all("img")
    no_alt = [i for i in imgs if not i.get("alt", "").strip()]
    if not imgs:
        add("WARN", "No images found on the page")
    elif no_alt:
        add("WARN", f"{len(no_alt)} of {len(imgs)} images are missing alt text")
    else:
        add("PASS", f"All {len(imgs)} images have alt text")
    img_urls = []
    for i in imgs:
        src = i.get("src") or i.get("data-src") or i.get("data-lazy-src") or ""
        if src and not src.startswith("data:"):
            full = urljoin(final, src)
            if full not in img_urls:
                img_urls.append(full)
    exts = [os.path.splitext(urlparse(u).path)[1].lower() for u in img_urls]
    old_fmt = sum(1 for e in exts if e in (".jpg", ".jpeg", ".png", ".gif", ".bmp"))
    known = sum(1 for e in exts if e)
    if known:
        if old_fmt / known >= 0.5:
            add("WARN", f"{old_fmt} of {known} images use older formats (JPG/PNG/GIF), consider WebP or AVIF")
        else:
            add("PASS", "Images mostly use modern formats (WebP/AVIF/SVG)")

    # ---- Links ----
    internal, external = [], []
    for a in soup.find_all("a", href=True):
        full = urljoin(final, a["href"]).split("#")[0]
        p = urlparse(full)
        if p.scheme not in ("http", "https") or not full:
            continue
        bucket = internal if p.netloc == pu.netloc else external
        if full not in bucket:
            bucket.append(full)

    has_og = bool(soup.find("meta", property="og:title") and soup.find("meta", property="og:image"))
    has_schema = "application/ld+json" in r.text
    blog_info = blog_signals(soup) if mode == "blog" else None

    # ---- Word count + keyword in body ----
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    wordlist = soup.get_text(" ", strip=True).split()
    words = len(wordlist)
    if mode == "blog":
        if words < 600:
            add("WARN", f"Short for a blog post ({words} words, aim for 800+)")
        else:
            add("PASS", f"Good post length ({words} words)")
        if len(internal) < 3:
            add("WARN", f"Only {len(internal)} internal link(s), add 3+ links to related posts or services")
        else:
            add("PASS", f"Internal links: {len(internal)}")
        if external:
            add("PASS", f"External links: {len(external)}")
        else:
            add("WARN", "No external links, cite 1-2 trusted sources to build credibility")
    else:
        if words < 300:
            add("WARN", f"Thin content ({words} words, aim for 300+)")
        else:
            add("PASS", f"Word count: {words}")
        if not internal:
            add("WARN", "No internal links found")
        else:
            add("PASS", f"Internal links: {len(internal)}, External links: {len(external)}")
    add("PASS" if has_og else "WARN",
        "Open Graph tags present (good for social sharing)" if has_og
        else "Open Graph tags (og:title / og:image) are missing")
    if mode == "blog":
        types, has_author, has_date = blog_info
        art = sorted(types & ARTICLE_TYPES)
        if art:
            add("PASS", f"Article schema found ({', '.join(art)})")
        else:
            add("WARN", "No Article/BlogPosting schema found, add it so Google knows this is a blog post")
        add("PASS" if has_author else "WARN",
            "Author is declared (builds trust)" if has_author
            else "No author found, show a visible author name or add author markup")
        add("PASS" if has_date else "WARN",
            "Publish date found" if has_date
            else "No publish date found, show the date on the post and in the schema")
        seg = [x for x in unquote(pu.path).split("/") if x]
        slug = os.path.splitext(seg[-1])[0] if seg else ""
        issues = []
        if not slug:
            issues.append("no post slug (this looks like the homepage)")
        if pu.query:
            issues.append("query string")
        if any(c.isupper() for c in slug):
            issues.append("uppercase letters")
        if "_" in slug:
            issues.append("underscores")
        if len(slug) > 75:
            issues.append(f"too long ({len(slug)} chars)")
        if issues:
            add("WARN", f"URL slug could be cleaner: {', '.join(issues)}")
        else:
            add("PASS", "URL slug is clean and readable")
    else:
        add("PASS" if has_schema else "WARN",
            "Schema markup (JSON-LD) found" if has_schema else "No schema markup found")

    if mode == "page":
        # ---- robots.txt & sitemap.xml ----
        robots_txt = None
        try:
            rr = requests.get(root + "/robots.txt", headers=HEADERS, timeout=8)
            if rr.status_code == 200 and "html" not in rr.headers.get("Content-Type", "").lower():
                robots_txt = rr.text
        except requests.RequestException:
            pass
        sm_url = None
        if robots_txt is None:
            add("WARN", "robots.txt not found")
        else:
            agent_all, blocked = False, False
            for line in robots_txt.splitlines():
                ln = line.split("#")[0].strip()
                low = ln.lower().replace(" ", "")
                if low.startswith("user-agent:"):
                    agent_all = low.split(":", 1)[1] == "*"
                elif agent_all and low == "disallow:/":
                    blocked = True
                elif low.startswith("sitemap:") and not sm_url:
                    sm_url = ln.split(":", 1)[1].strip()
            if blocked:
                add("FAIL", "robots.txt blocks all crawlers (Disallow: /)")
            else:
                add("PASS", "robots.txt found")
        sitemap_ok = False
        try:
            sr = requests.get(sm_url or root + "/sitemap.xml", headers=HEADERS, timeout=8)
            head_txt = sr.text[:5000].lower()
            sitemap_ok = sr.status_code == 200 and (
                "<urlset" in head_txt or "<sitemapindex" in head_txt or (sm_url or "").endswith(".gz"))
        except requests.RequestException:
            pass
        add("PASS" if sitemap_ok else "WARN",
            "XML sitemap found" if sitemap_ok else "XML sitemap not found (checked robots.txt and /sitemap.xml)")

    # ---- Broken links + image weight ----
    links_to_check = (internal + external)[:30]
    imgs_to_check = img_urls[:15]
    with ThreadPoolExecutor(max_workers=10) as ex:
        lf = [(u, ex.submit(head_status, u)) for u in links_to_check]
        imf = [(u, ex.submit(head_status, u)) for u in imgs_to_check]
        link_res = [(u, f.result()[0]) for u, f in lf]
        img_sizes = [f.result()[1] for _, f in imf if f.result()[1] is not None]
    broken = [(u, s) for u, s in link_res if s is not None and (s in (404, 410) or s >= 500)]
    unverified = [u for u, s in link_res if s is None]
    total_links = len(internal) + len(external)
    if links_to_check:
        if broken:
            sample = ", ".join(f"{short_url(u)} ({s})" for u, s in broken[:3])
            add("FAIL", f"{len(broken)} broken link(s) found (checked {len(links_to_check)} of {total_links}): {sample}")
        if unverified:
            sample = ", ".join(short_url(u) for u in unverified[:3])
            add("WARN", f"{len(unverified)} link(s) could not be verified (no response after a retry): {sample}")
        if not broken and not unverified:
            add("PASS", f"No broken links found (checked {len(links_to_check)} of {total_links})")
    if img_sizes:
        heavy = [s for s in img_sizes if s > 300 * 1024]
        if heavy:
            add("WARN", f"{len(heavy)} of {len(img_sizes)} checked images are over 300 KB "
                        f"(largest {max(heavy) / 1024:.0f} KB), compress them")
        else:
            add("PASS", f"No heavy images found (checked {len(img_sizes)})")

    # ---- Target keyword ----
    if kw:
        def kwcheck(found, where):
            add("PASS" if found else "WARN",
                f'Target keyword "{keyword.strip()}" found in {where}' if found
                else f'Target keyword "{keyword.strip()}" is missing from {where}')
        kwcheck(kw in title.lower(), "the title")
        kwcheck(any(kw in clean(h.get_text(" ")).lower() for h in h1s), "the H1")
        kwcheck(kw in desc.lower(), "the meta description")
        slug = unquote(pu.path).lower().replace("-", " ").replace("_", " ").replace("/", " ")
        kwcheck(kw in slug, "the URL")
        kwcheck(kw in " ".join(wordlist[:100]).lower(), "the first 100 words")

    return results, None, {"title": title, "desc": desc, "final_url": final,
                           "h1": clean(h1s[0].get_text(" ")) if h1s else "", "mode": mode,
                           "words": words, "images": len(imgs)}


def mark_duplicates(sites):
    """Flags duplicate titles / descriptions among audited pages of the same domain."""
    by_domain = {}
    for s in sites:
        if not s["error"]:
            by_domain.setdefault(domain_of(s["url"]), []).append(s)
    for pages in by_domain.values():
        if len(pages) < 2:
            continue
        for field, label in (("title", "title"), ("desc", "meta description")):
            for s in pages:
                val = (s["meta"].get(field) or "").strip().lower()
                if not val:
                    continue
                same = [o for o in pages if o is not s and (o["meta"].get(field) or "").strip().lower() == val]
                if same:
                    where = ", ".join((urlparse(o["url"]).path or "/") for o in same)
                    s["results"].append(("WARN", f"Duplicate {label}, also used on: {where}"))
                else:
                    s["results"].append(("PASS", f"Unique {label} among the audited pages"))




BG = "#f0f7ff"
CARD = "#ffffff"
HEADER_BG = "#0369a1"
HEADER_SUB = "#f59e0b"
ACCENT = "#0d9488"
ACCENT_HOVER = "#0f766e"
BTN_SOFT = "#e0f2fe"
BTN_SOFT_HOVER = "#bae6fd"
TEXT = "#0f172a"
MUTED = "#475569"
BORDER = "#bae6fd"
FONT = "Segoe UI"
COL = {
    "PASS": ("#059669", "#d1fae5", "#6ee7b7", "PASS"),
    "WARN": ("#d97706", "#fef3c7", "#fcd34d", "WARN"),
    "FAIL": ("#e11d48", "#ffe4e6", "#fda4af", "FAIL"),
}
ORDER = {"FAIL": 0, "WARN": 1, "PASS": 2}

def build_report(url, results, footer=True, mode=None):
    """Builds a well-structured, clean text report that pastes neatly anywhere."""
    total = len(results)
    n = {k: sum(1 for s, _ in results if s == k) for k in ("FAIL", "WARN", "PASS")}
    pct = round(n["PASS"] / total * 100) if total else 0
    grade = ("Excellent" if pct >= 90 else "Good" if pct >= 75
             else "Needs Improvement" if pct >= 50 else "Poor")
    div = "----------------------------------------"
    lines = [
        "========================================",
        "             SEO AUDIT REPORT",
        "========================================",
        f"Website  : {url}",
        f"Date     : {datetime.now().strftime('%d %b %Y, %I:%M %p')}",
        f"Score    : {pct}/100 ({grade})",
        f"Summary  : {n['PASS']} Passed  |  {n['WARN']} Warnings  |  {n['FAIL']} Failed  (Total: {total})",
    ]
    if mode:
        lines.insert(4, f"Type     : {MODES.get(mode, mode)}")

    for key, title, tag in (
        ("FAIL", "CRITICAL ISSUES", "[FAIL]"),
        ("WARN", "WARNINGS", "[WARN]"),
        ("PASS", "PASSED CHECKS", "[PASS]"),
    ):
        items = [m for s, m in results if s == key]
        if items:
            lines += ["", div, f"{title} ({len(items)})", div]
            for idx, m in enumerate(items, 1):
                lines.append(f"  {idx}. {tag} {m}")
                if key in ("FAIL", "WARN"):
                    lines.append(f"       Fix: {get_solution(key, m)}")

    if footer:
        lines += ["", "========================================",
                  "Generated with SEO Auditor by Shivam Digital Marketer"]
    return "\n".join(lines)


MAX_URLS = 5
HINT = f"Enter up to {MAX_URLS} website URLs, one per line (e.g. https://example.com)"


def score_of(results):
    if not results:
        return 0
    return round(sum(1 for s, _ in results if s == "PASS") / len(results) * 100)


def score_color(pct):
    return COL["PASS"][0] if pct >= 80 else COL["WARN"][0] if pct >= 50 else COL["FAIL"][0]


def domain_of(url):
    d = urlparse(url).netloc or url
    return d[4:] if d.startswith("www.") else d


def counts_of(results):
    return {k: sum(1 for s, _ in results if s == k) for k in ("FAIL", "WARN", "PASS")}


def parse_urls(raw):
    urls = []
    for part in raw.replace(",", " ").split():
        if not part.startswith("http"):
            part = "https://" + part
        if part not in urls:
            urls.append(part)
    return urls


def build_bulk_report(sites):
    lines = [
        "========================================",
        "         BULK SEO AUDIT REPORT",
        "========================================",
        f"Date             : {datetime.now().strftime('%d %b %Y, %I:%M %p')}",
        f"Websites Audited : {len(sites)}",
        "",
        "----------------------------------------",
        "OVERVIEW SUMMARY",
        "----------------------------------------",
    ]
    for idx, s in enumerate(sites, 1):
        if s["error"]:
            lines.append(f"  {idx}. {s['url']}  -->  Error: {s['error']}")
        else:
            n = counts_of(s["results"])
            lines.append(f"  {idx}. {domain_of(s['url'])}  -->  {score_of(s['results'])}/100  "
                         f"({n['FAIL']} Fail, {n['WARN']} Warn, {n['PASS']} Pass)")

    for s in sites:
        lines += ["", ""]
        if s["error"]:
            lines += [
                "========================================",
                f"Website: {s['url']}",
                f"Could not be analyzed: {s['error']}",
                "========================================",
            ]
        else:
            lines.append(build_report(s["url"], s["results"], footer=False, mode=(s.get("meta") or {}).get("mode")))

    lines += ["", "========================================",
              "Generated with SEO Auditor by Shivam Digital Marketer"]
    return "\n".join(lines)




st.set_page_config(page_title="SEO Auditor", page_icon="🔎", layout="wide")

st.markdown(r"""
<style>
#MainMenu, footer, header {visibility:hidden;}
.stApp {background:#f0f7ff;}
.block-container {padding:0 1.2rem 1.2rem; max-width:1600px;}
.hero {background:#0369a1;color:white;padding:20px 28px 16px;margin:0 -1.2rem 14px;border-bottom:5px solid #f59e0b;}
.hero h1 {color:white;font-size:28px;margin:0;font-weight:750;}
.hero p {color:#e5f5ff;margin:7px 0 0;font-size:12px;font-weight:650;}
div[data-testid="stTextArea"] textarea, div[data-testid="stTextInput"] input {background:white!important;border:2px solid #b9e0f4!important;border-radius:0!important;color:#0f172a!important;}
div[data-testid="stTextArea"] textarea::placeholder {color:#64748b!important;opacity:1!important;}
div[data-testid="stButton"] button, div[data-testid="stDownloadButton"] button {border-radius:0!important;font-weight:700;min-height:42px;}
div[data-testid="stButton"] button[kind="primary"] {background:#0d9488;border:0;color:white;}
div[data-testid="stButton"] button[kind="secondary"] {background:#e0f2fe;color:#075985;border:0;}
.score-panel {background:white;border:2px solid #b9e0f4;border-top:6px solid #0369a1;padding:16px;min-height:455px;}
.score-heading {text-align:center;color:#075985;font-size:12px;font-weight:800;margin:2px 0 18px;}
.score-ring {width:164px;height:164px;border-radius:50%;margin:0 auto 30px;display:flex;align-items:center;justify-content:center;background:conic-gradient(#0788c4 var(--pct),#e1f1fb 0);position:relative;}
.score-ring:before {content:'';position:absolute;width:132px;height:132px;border-radius:50%;background:white;}
.score-value {position:relative;z-index:1;color:#075985;font-size:28px;font-weight:800;}
.count {display:flex;justify-content:space-between;padding:8px 12px;margin:6px 0;font-size:13px;font-weight:800;border:1px solid;}
.fail {color:#d21d45;background:#ffe8ed;border-color:#f3a5b5;} .warn {color:#c77700;background:#fff3c4;border-color:#f2d66c;} .pass {color:#00866d;background:#d5f8ec;border-color:#8fe2c6;}
.report-panel {background:white;border:2px solid #b9e0f4;min-height:360px;padding:22px;}
.report-placeholder {text-align:center;color:#475569;font-weight:750;padding:28px 8px;}
.issue {border:1px solid #c8e3f3;padding:12px 14px;margin:8px 0;background:white;color:#263746;}
.hint {padding-top:8px;color:#64748b;font-size:12px;}
</style>
<div class="hero"><h1>SEO Auditor</h1><p>Bulk Website Audit • by Shivam Digital Marketer</p></div>
""", unsafe_allow_html=True)

# Keep the original desktop app's input and report workflow.
if "seo_sites" not in st.session_state:
    st.session_state["seo_sites"] = []

left_input, right_buttons = st.columns([8.2, 1.05], gap="small")
with left_input:
    raw_urls = st.text_area("", placeholder="Enter up to 5 website URLs, one per line (e.g. https://example.com)", height=82, label_visibility="collapsed", key="url_input")
with right_buttons:
    st.write("")
    analyze = st.button("Analyze", type="primary", use_container_width=True)
    clear = st.button("Clear", use_container_width=True)

kcol, hintcol = st.columns([2.1, 5.9], gap="small")
with kcol:
    st.markdown('<div style="color:#075985;font-weight:700;font-size:13px">Target Keyword:</div>', unsafe_allow_html=True)
    keyword = st.text_input("", label_visibility="collapsed", key="target_keyword")
with hintcol:
    st.markdown('<div class="hint">Optional — checks title, H1, meta description, URL & first 100 words</div>', unsafe_allow_html=True)

if clear:
    st.session_state["seo_sites"] = []
    st.session_state["url_input"] = ""
    st.session_state["target_keyword"] = ""
    st.session_state.pop("selected_site", None)
    st.rerun()

if analyze:
    urls = parse_urls(raw_urls)
    if not urls:
        st.warning("Please enter at least one valid website URL.")
    else:
        urls = urls[:MAX_URLS]
        def audit_one(url):
            try:
                results, error, meta = run_checks(url, keyword.strip(), mode="page")
                return {"url": url, "results": results, "error": error, "meta": meta}
            except Exception as exc:
                return {"url": url, "results": [], "error": f"Unexpected error: {exc}", "meta": {}}
        with st.spinner(f"Analyzing {len(urls)} website(s). Please wait..."):
            with ThreadPoolExecutor(max_workers=min(3, len(urls))) as executor:
                sites = list(executor.map(audit_one, urls))
            mark_duplicates(sites)
        st.session_state["seo_sites"] = sites
        st.session_state["selected_site"] = 0

sites = st.session_state.get("seo_sites", [])
if sites:
    selected_index = st.session_state.get("selected_site", 0)
    if selected_index >= len(sites):
        selected_index = 0
    if len(sites) > 1:
        choices = [f"{i+1}. {domain_of(item['url'])}" for i, item in enumerate(sites)]
        selected = st.selectbox("Choose website report", choices, index=selected_index)
        selected_index = choices.index(selected)
        st.session_state["selected_site"] = selected_index
    site = sites[selected_index]
    if site["error"]:
        score, counts = 0, {"FAIL": 0, "WARN": 0, "PASS": 0}
    else:
        score, counts = score_of(site["results"]), counts_of(site["results"])
    lcol, rcol = st.columns([2.65, 7.35], gap="medium")
    with lcol:
        ring_value = score if not site["error"] else "—"
        st.markdown(f'<div class="score-panel"><div class="score-heading">SEO SCORE</div><div class="score-ring" style="--pct:{score}%"><div class="score-value">{ring_value}</div></div><div class="count fail"><span>FAIL</span><span>{counts["FAIL"]}</span></div><div class="count warn"><span>WARN</span><span>{counts["WARN"]}</span></div><div class="count pass"><span>PASS</span><span>{counts["PASS"]}</span></div></div>', unsafe_allow_html=True)
        if not site["error"]:
            st.download_button("Copy Report", data=build_report(site["url"], site["results"], mode=(site.get("meta") or {}).get("mode")), file_name="seo_audit_report.txt", mime="text/plain", use_container_width=True)
            st.download_button("Copy All Reports", data=build_bulk_report(sites), file_name="seo_audit_all_reports.txt", mime="text/plain", use_container_width=True)
    with rcol:
        if site["error"]:
            st.error(f"Could not analyze {site['url']}: {site['error']}")
        else:
            filter_choice = st.radio("", ["ALL", "FAIL", "WARN", "PASS"], horizontal=True, label_visibility="collapsed", key=f"status_filter_{selected_index}")
            ordered = sorted(site["results"], key=lambda item: ORDER[item[0]])
            if filter_choice != "ALL":
                ordered = [item for item in ordered if item[0] == filter_choice]
            st.markdown('<div class="report-panel">', unsafe_allow_html=True)
            st.markdown(f"**{site['url']}**")
            if not ordered:
                st.info("No checks in this category.")
            for status, message in ordered:
                icon = "❌" if status == "FAIL" else "⚠️" if status == "WARN" else "✓"
                st.markdown(f"<div class='issue'><b>{icon} {status}</b> · {message}</div>", unsafe_allow_html=True)
                if status in ("FAIL", "WARN"):
                    st.caption("Suggested fix: " + get_solution(status, message))
            st.markdown('</div>', unsafe_allow_html=True)
else:
    lcol, rcol = st.columns([2.65, 7.35], gap="medium")
    with lcol:
        st.markdown('<div class="score-panel"><div class="score-heading">SEO SCORE</div><div class="score-ring" style="--pct:0%"><div class="score-value">—</div></div><div class="count fail"><span>FAIL</span><span>0</span></div><div class="count warn"><span>WARN</span><span>0</span></div><div class="count pass"><span>PASS</span><span>0</span></div></div>', unsafe_allow_html=True)
        st.button("Copy Report", disabled=True, use_container_width=True)
        st.button("Copy All Reports", disabled=True, use_container_width=True)
    with rcol:
        st.markdown('<div class="report-panel"><div class="report-placeholder">Add website URLs above and hit Analyze to view SEO report & solutions</div></div>', unsafe_allow_html=True)

st.caption("SEO Auditor • Bulk Website Audit")
