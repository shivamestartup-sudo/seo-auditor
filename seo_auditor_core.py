import json
import os
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

MODES = {"page": "Service / website page", "blog": "Blog post"}
ARTICLE_TYPES = {"Article", "BlogPosting", "NewsArticle", "TechArticle"}
MAX_URLS = 5
HINT = f"Enter up to {MAX_URLS} website URLs, one per line (e.g. https://example.com)"

COL = {
    "PASS": ("#059669", "#d1fae5", "#6ee7b7", "PASS"),
    "WARN": ("#d97706", "#fef3c7", "#fcd34d", "WARN"),
    "FAIL": ("#e11d48", "#ffe4e6", "#fda4af", "FAIL"),
}
ORDER = {"FAIL": 0, "WARN": 1, "PASS": 2}

STOP = set("""a an and are as at be but by for from has have how i if in into is it its of on or our that the their
them then there these they this to was we were what when where which who will with you your can do does not no so than
too very more most also just about over under up out all any each other such per via get""".split())
GENERIC = {"conclusion", "related", "comments", "share", "menu", "contents", "navigation", "subscribe",
           "newsletter", "search", "categories", "tags", "follow", "reply", "recent", "popular", "posts"}


def clean(text):
    return " ".join(text.split())


def head_status(url, timeout=6):
    """Returns (status_code, content_length). status None = could not connect."""
    r = None
    try:
        r = requests.head(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
    except requests.RequestException:
        pass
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


def detect_mode(url, selected_mode="page"):
    if selected_mode == "blog":
        return "blog"
    segments = [seg.lower() for seg in urlparse(url).path.split("/") if seg]
    if any(seg in ("blog", "blogs") for seg in segments):
        return "blog"
    return "page"


def blog_signals(soup):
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

    if r.status_code == 200:
        add("PASS", "Status code 200 OK")
    else:
        add("FAIL", f"Page returned status code {r.status_code} (expected 200)")
    if final.startswith("https://"):
        add("PASS", "Site uses HTTPS")
    else:
        add("FAIL", "Site is not using HTTPS")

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

    title = clean(soup.title.get_text()) if soup.title else ""
    if not title:
        add("FAIL", "Title tag is missing")
    elif len(title) > 60:
        add("WARN", f"Title is too long ({len(title)} chars, keep it under 60): {title}")
    elif len(title) < 30:
        add("WARN", f"Title is too short ({len(title)} chars, 30-60 is ideal): {title}")
    else:
        add("PASS", f"Title length is good ({len(title)} chars): {title}")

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


def domain_of(url):
    d = urlparse(url).netloc or url
    return d[4:] if d.startswith("www.") else d


def mark_duplicates(sites):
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


def score_of(results):
    if not results:
        return 0
    return round(sum(1 for s, _ in results if s == "PASS") / len(results) * 100)


def score_color(pct):
    return COL["PASS"][0] if pct >= 80 else COL["WARN"][0] if pct >= 50 else COL["FAIL"][0]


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


def build_report(url, results, footer=True, mode=None):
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
            lines.append(f"{s['url']}  -->  Error: {s['error']}")
        else:
            lines.append(build_report(s["url"], s["results"], footer=False, mode=(s.get("meta") or {}).get("mode")))

    lines += ["", "========================================",
              "Generated with SEO Auditor by Shivam Digital Marketer"]
    return "\n".join(lines)


# =====================================================================
#  COMPETITOR COMPARISON LOGIC
# =====================================================================
def short_site(url):
    host = urlparse(url).netloc or url
    return host[4:] if host.startswith("www.") else host


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9][a-z0-9'-]+", text.lower()) if len(w) > 2 and w not in STOP]


def phrases(text, min_count):
    words = re.findall(r"[a-z0-9][a-z0-9'-]*", text.lower())
    c = Counter()
    for n in (2, 3):
        for i in range(len(words) - n + 1):
            g = words[i:i + n]
            if g[0] in STOP or g[-1] in STOP or any(len(w) < 3 for w in (g[0], g[-1])):
                continue
            c[" ".join(g)] += 1
    return Counter({k: v for k, v in c.items() if v >= min_count})


def dedupe(counter, limit):
    kept = []
    for k, v in sorted(counter.items(), key=lambda x: (-len(x[0].split()), -x[1]))[:400]:
        if any(k in big and v <= bv * 1.25 for big, bv in kept):
            continue
        kept.append((k, v))
    return sorted(kept, key=lambda x: -x[1])[:limit]


def fetch_profile(url):
    r = requests.get(url, headers=HEADERS, timeout=20)
    if r.status_code != 200:
        raise ValueError(f"{url} returned status code {r.status_code}")
    soup = BeautifulSoup(r.text, "html.parser")
    final = r.url
    p = {"url": final, "time": r.elapsed.total_seconds()}
    p["title"] = clean(soup.title.get_text()) if soup.title else ""
    md = soup.find("meta", attrs={"name": "description"})
    p["desc"] = clean(md.get("content", "")) if md else ""
    p["h1"] = [clean(h.get_text(" ")) for h in soup.find_all("h1")]

    types = set()

    def walk(n):
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            ty = n.get("@type")
            for x in (ty if isinstance(ty, list) else [ty]):
                if isinstance(x, str):
                    types.add(x)
            for v in n.values():
                if isinstance(v, (dict, list)):
                    walk(v)

    for sc in soup.find_all("script", type="application/ld+json"):
        try:
            walk(json.loads(sc.string or sc.get_text() or ""))
        except ValueError:
            pass
    p["schema"] = types
    p["video"] = bool(soup.find("video") or soup.find("iframe", src=re.compile("youtube|youtu\\.be|vimeo", re.I)))
    p["toc"] = bool(soup.find(id=re.compile("toc|table-of-contents", re.I))
                    or soup.find(class_=re.compile("toc|table-of-contents", re.I)))
    heads = [clean(h.get_text(" ")) for h in soup.find_all(["h2", "h3"])]
    p["faq"] = "FAQPage" in types or any(re.search(r"\bfaq|frequently asked", h, re.I) for h in heads)
    p["author"] = bool(soup.find("meta", attrs={"name": "author"}) or soup.find(attrs={"rel": "author"})
                       or soup.find(class_=re.compile("author|byline", re.I)))
    p["date"] = bool(soup.find("time", attrs={"datetime": True})
                     or soup.find("meta", attrs={"property": "article:published_time"}))
    for t_ in soup(["script", "style", "noscript", "nav", "footer", "header", "aside", "form"]):
        t_.decompose()
    root = soup.find("main") or soup.find("article") or soup.body or soup
    p["h2"] = [clean(h.get_text(" ")) for h in root.find_all("h2")]
    p["h3"] = [clean(h.get_text(" ")) for h in root.find_all("h3")]
    imgs = root.find_all("img")
    p["images"] = len(imgs)
    p["alt"] = sum(1 for i in imgs if i.get("alt", "").strip())
    p["tables"] = len(root.find_all("table"))
    p["lists"] = len(root.find_all(["ul", "ol"]))
    host = urlparse(final).netloc
    internal = external = 0
    for a in root.find_all("a", href=True):
        pu = urlparse(urljoin(final, a["href"]))
        if pu.scheme in ("http", "https"):
            if pu.netloc == host:
                internal += 1
            else:
                external += 1
    p["internal"], p["external"] = internal, external
    p["text"] = root.get_text(" ", strip=True)
    p["words"] = len(p["text"].split())
    return p


def compare_pages(you, comp, kw):
    kw = kw.strip().lower()
    y, c = you, comp
    rows = []
    more = lambda n, word: f"{n} more {word}{'' if n == 1 else 's'}"

    def add(label, a, b, verdict, tier, why, fix=""):
        rows.append({"label": label, "you": a, "comp": b, "verdict": verdict, "tier": tier, "why": why,
                     "fix": fix if verdict in ("gap", "todo") else ""})

    def num(label, a, b, tier, why, fix, less=False, fmt=lambda x: f"{x:g}"):
        if less:
            v = "gap" if a > b * 1.5 and a > 1 else ("ahead" if b > a * 1.5 and b > 1 else "ok")
        else:
            v = "gap" if b > 0 and a < b * 0.8 else ("ahead" if a > b * 1.25 and a > 0 else "ok")
        add(label, fmt(a), fmt(b), v, tier, why, fix)

    def flag(label, a, b, tier, why, fix, todo=False):
        v = "gap" if (b and not a) else "ahead" if (a and not b) else ("todo" if todo and not a else "ok")
        add(label, "Yes" if a else "No", "Yes" if b else "No", v, tier, why, fix)

    if kw:
        K = f'"{kw}"'
        has = lambda text: kw in text.lower()
        flag("Keyword in the title", has(y["title"]), has(c["title"]), 1,
             "Google reads the title first to understand what the page is about.",
             f"Put {K} in your page title, as close to the start as you can.", True)
        flag("Keyword in the H1 (main heading)", any(has(h) for h in y["h1"]), any(has(h) for h in c["h1"]), 1,
             "The H1 is the main headline. It should clearly say what the page is about.",
             f"Use {K} in your H1 heading.", True)
        flag("Keyword in the meta description", has(y["desc"]), has(c["desc"]), 1,
             "This is the short text under your link in Google. Matching words turn bold, which gets more clicks.",
             f"Write a meta description of 70-155 characters that includes {K}.", True)
        first = lambda p_: has(" ".join(p_["text"].split()[:100]))
        flag("Keyword in the first 100 words", first(y), first(c), 1,
             "Mentioning the topic early shows readers and Google that the page answers their search.",
             f"Mention {K} in the first two sentences of the page.", True)
        hk = lambda p_: sum(has(h) for h in p_["h2"] + p_["h3"])
        flag("Keyword in sub-headings (H2 / H3)", hk(y) > 0, hk(c) > 0, 1,
             "Sub-headings that include the topic show the page covers it in depth.",
             f"Use {K} or a close variation in 1-2 sub-headings.", True)
        ua, ub = y["text"].lower().count(kw), c["text"].lower().count(kw)
        num("Times the keyword is used in the text", ua, ub, 1,
            "Using the keyword naturally a few times shows it is the main topic. Too many times looks spammy.",
            f"Use {K} a little more, but naturally (competitor: {ub} times, you: {ua}).")
    num("Content length (words)", y["words"], c["words"], 1,
        "Longer pages usually answer more questions, so they can rank for more searches.",
        f"The competitor has {c['words']} words and you have {y['words']}. Add about "
        f"{max(c['words'] - y['words'], 0)} words of useful detail (examples, steps, FAQs), not filler.")
    num("Links to your other pages (internal)", y["internal"], c["internal"], 1,
        "Links to your own related pages share strength with them and keep visitors reading.",
        f"Add about {more(max(c['internal'] - y['internal'], 0), 'link')} inside the content to your related pages, "
        "with clear link text.")
    num("Links to outside sources (external)", y["external"], c["external"], 1,
        "Linking to trusted sources shows your content is researched and reliable.",
        f"The competitor links to {c['external']} outside source{'' if c['external'] == 1 else 's'}, you link to {y['external']}. "
        "Add 2-3 links to trusted sites, such as official or government pages.")

    num("Sections (H2 headings)", len(y["h2"]), len(c["h2"]), 2,
        "Sections make the page easy to scan and cover more sub-topics.",
        f"Add about {more(max(len(c['h2']) - len(y['h2']), 0), 'section')} (H2) for sub-topics people search for.")
    num("Sub-sections (H3 headings)", len(y["h3"]), len(c["h3"]), 2,
        "Smaller parts inside a section show extra depth.",
        f"Split long sections with about {more(max(len(c['h3']) - len(y['h3']), 0), 'H3 heading')}.")
    flag("FAQ section or FAQ schema", y["faq"], c["faq"], 2,
         "Real questions with short answers can appear as rich results in Google.",
         "Add an FAQ section with 4-6 real questions, and mark it up with FAQPage schema.")
    miss = c["schema"] - y["schema"]
    add("Schema markup (structured data)", ", ".join(sorted(y["schema"])) or "None",
        ", ".join(sorted(c["schema"])) or "None",
        "gap" if miss else ("ahead" if y["schema"] - c["schema"] else "ok"), 2,
        "Schema is hidden code that tells Google exactly what the page is (article, FAQ, product...).",
        "Add schema for: " + ", ".join(sorted(miss)) + ". An SEO plugin can do this for you.")
    num("Images", y["images"], c["images"], 2,
        "Relevant pictures, charts and screenshots keep people on the page longer.",
        f"Add about {more(max(c['images'] - y['images'], 0), 'relevant image')}, charts or screenshots.")
    num("Images with alt text", y["alt"], c["alt"], 2,
        "Alt text describes an image to Google and to people using screen readers.",
        "Give every image a short alt text that describes it (use the topic where it fits).")
    num("Tables", y["tables"], c["tables"], 2,
        "Tables make comparisons easy to read and can win a spot in Google's answer boxes.",
        "Add a simple comparison or summary table.")
    num("Bullet / numbered lists", y["lists"], c["lists"], 2,
        "Lists are easy to read and are often copied into Google's answer boxes.",
        f"Turn key points into bullet or numbered lists (competitor: {c['lists']}, you: {y['lists']}).")

    flag("Video on the page", y["video"], c["video"], 3, "A video can keep visitors on the page longer.",
         "Embed one helpful video, even a short explainer.")
    flag("Table of contents", y["toc"], c["toc"], 3, "Jump links help readers move around long pages.",
         "Add a clickable table of contents near the top.")
    flag("Author shown", y["author"], c["author"], 3, "A named author makes the page feel more trustworthy.",
         "Show the author's name with a short bio.")
    flag("Publish date shown", y["date"], c["date"], 3, "A date shows the information is fresh.",
         "Show the publish date and the last updated date.")
    tl, ml = len(y["title"]), len(y["desc"])
    add("Title length", f"{tl} chars", f"{len(c['title'])} chars", "ok" if 30 <= tl <= 60 else "todo", 3,
        "Google shows about 60 characters of a title. The rest is cut off.",
        f"Your title has {tl} characters. Rewrite it to 30-60 characters.")
    add("Meta description length", f"{ml} chars", f"{len(c['desc'])} chars", "ok" if 70 <= ml <= 155 else "todo", 3,
        "Google shows about 155 characters of the description. The rest is cut off.",
        f"Your description has {ml} characters. Rewrite it to 70-155 characters.")
    num("Server response time", round(y["time"], 2), round(c["time"], 2), 3,
        "Fast pages feel better to visitors and are easier for Google to crawl.",
        f"Your page is slower ({y['time']:.2f} s vs {c['time']:.2f} s). Check hosting, caching and image sizes.",
        less=True, fmt=lambda x: f"{x:.2f} s")

    wt = {1: 3, 2: 2, 3: 1}
    total_w = sum(wt[r["tier"]] for r in rows)
    pct = round(100 * sum(wt[r["tier"]] for r in rows if r["verdict"] != "gap") / total_w) if total_w else 0
    gaps = [r for r in rows if r["verdict"] == "gap"]
    todos = [r for r in rows if r["verdict"] == "todo"]
    ahead = sum(1 for r in rows if r["verdict"] == "ahead")

    your_tokens = set(tokens(y["text"] + " " + " ".join(y["h2"] + y["h3"])))
    missing_topics, seen = [], set()
    for h in c["h2"] + c["h3"]:
        toks = set(tokens(h))
        if not toks or toks & GENERIC or len(h) > 120 or h.lower() in seen:
            continue
        seen.add(h.lower())
        if sum(1 for w in toks if w in your_tokens) / len(toks) < 0.6:
            missing_topics.append(h)
    need = 3 if c["words"] > 800 else 2
    your_low = y["text"].lower()
    cphr = phrases(c["text"], need)
    top_phr = dedupe(cphr, 80)
    missing_terms = [(k, v) for k, v in top_phr if k not in your_low][:15]
    head = " ".join(c["h1"] + [c["title"], c["desc"], unquote(urlparse(c["url"]).path).replace("-", " ")])
    target = [k for k, _ in phrases(head + " " + head, 2).most_common(8)]
    body_top = [f"{k} ({v}x)" for k, v in top_phr[:10]]

    fixes = [f"{r['label']}: {r['fix']}" for r in sorted(gaps, key=lambda r: r["tier"])]
    if missing_topics:
        pos = sum(1 for r in gaps if r["tier"] == 1)
        fixes.insert(pos, "Missing topics: add a short section about " + "; ".join(missing_topics[:5]) + ".")
    fixes += [f"{r['label']}: {r['fix']}" for r in todos]
    fixes = [f"{i}.  {f}" for i, f in enumerate(fixes[:8], 1)] or [
        "Nothing urgent. Your page already matches the competitor on every tracked point."]

    n_tier = lambda t_: sum(1 for r in gaps if r["tier"] == t_)
    if pct >= 80:
        verdict = f"Good news. Your page already matches the competitor on {pct}% of what matters."
    elif pct >= 50:
        verdict = (f"Your page matches the competitor on {pct}% of what matters. Fix the red items below, "
                   "starting from the top, to catch up.")
    else:
        verdict = (f"Your page is behind. It matches the competitor on only {pct}% of what matters. "
                   "Start with the red items under High Impact.")
    F, W, P = COL["FAIL"], COL["WARN"], COL["PASS"]
    tiers = {1: ("HIGH IMPACT", "These affect your ranking the most. Fix these first.", F[0]),
             2: ("MEDIUM IMPACT", "Worth doing after the high-impact items.", "#b45309"),
             3: ("LOW IMPACT", "Small extras. Do these last.", "#64748b")}
    sections = [
        {"kind": "hero", "pct": pct, "text": verdict, "chips": [
            ("high-impact gaps", n_tier(1), F[0], F[1]), ("medium gaps", n_tier(2), W[0], W[1]),
            ("low gaps", n_tier(3), "#475569", "#e2e8f0"), ("you are ahead", ahead, P[0], P[1])]},
        {"kind": "list", "title": "FIX THESE FIRST", "sub": "Your to-do list, most important first.",
         "items": fixes, "accent": "#b45309", "plain": True},
    ]
    for t_, (title, sub, accent) in tiers.items():
        sec = {"kind": "tier", "title": title, "sub": sub, "accent": accent,
               "rows": [r for r in rows if r["tier"] == t_]}
        if t_ == 1 and not kw:
            sec["note"] = "Tip: type a target keyword above and click Compare again to unlock the keyword checks."
        sections.append(sec)
    sections += [
        {"kind": "list", "title": "TOPICS YOUR COMPETITOR COVERS (AND YOU DON'T)",
         "sub": "Add a short section about each of these.",
         "items": missing_topics[:20] or ["None found. Your page covers all their headings."]},
        {"kind": "list", "title": "WORDS AND PHRASES THEY REPEAT (YOU NEVER USE THEM)",
         "sub": "Use these naturally, only where they make sense.",
         "items": [f"{k}  (they use it {v} times)" for k, v in missing_terms] or ["None found."]},
        {"kind": "list", "title": "WHAT THEY SEEM TO TARGET",
         "sub": "A guess from their title, headings and repeated phrases. Real ranking data is not available here.",
         "items": (["From title / H1 / URL: " + ", ".join(target)] if target else [])
                  + (["Repeated in the text: " + ", ".join(body_top)] if body_top else []) or ["Not enough text to tell."]},
    ]
    return sections


def build_compare_report(you_url, comp_url, sections):
    tag = {"gap": "  [GAP]", "todo": "  [TO DO]", "ahead": "  [AHEAD]"}
    lines = [
        "COMPETITOR COMPARISON REPORT",
        "",
        f"Your page ({short_site(you_url)}): {you_url}",
        f"Competitor ({short_site(comp_url)}): {comp_url}",
    ]
    for s in sections:
        if s["kind"] == "hero":
            lines += ["", f"MATCH SCORE: {s['pct']}%", s["text"]]
        elif s["kind"] == "list":
            lines += ["", s["title"]] + [i if s.get("plain") else f"\u2022 {i}" for i in s["items"]]
        else:
            lines += ["", f"{s['title']} - {s['sub']}"]
            for r in s["rows"]:
                lines.append(
                    f"\u2022 {r['label']}: you ({short_site(you_url)}) {r['you']} | "
                    f"competitor ({short_site(comp_url)}) {r['comp']}{tag.get(r['verdict'], '')}"
                )
                if r["fix"]:
                    lines.append(f"    What to do: {r['fix']}")
    lines += ["", "Generated with SEO Auditor by Shivam Digital Marketer"]
    return "\n".join(lines)
