"""
SEO Auditor v4 (bulk audit + extended checks) - Ocean Blue & Amber UI Edition
Double click to run. Needs Python + requests + beautifulsoup4.
To change colors/fonts, edit the DESIGN SETTINGS section below.
"""
import queue
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import tkinter as tk
from tkinter import ttk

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
#  DESIGN SETTINGS: Ocean Blue & Warm Amber Palette (No Purple)
# =====================================================================
BG = "#f0f7ff"            # soft sky-blue canvas
CARD = "#ffffff"          # crisp white card
HEADER_BG = "#0369a1"     # deep ocean blue
HEADER_SUB = "#f59e0b"    # warm amber accent strip
ACCENT = "#0d9488"        # lively teal primary CTA
ACCENT_HOVER = "#0f766e"
BTN_SOFT = "#e0f2fe"
BTN_SOFT_HOVER = "#bae6fd"
TEXT = "#0f172a"
MUTED = "#475569"
BORDER = "#bae6fd"
FONT = "Segoe UI"


def make_btn(parent, text, cmd, bg, fg="white", hover=None, padx=18, pady=9, size=10):
    b = tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg,
                  activebackground=hover or bg, activeforeground=fg,
                  relief="flat", bd=0, font=(FONT, size, "bold"),
                  padx=padx, pady=pady, cursor="hand2")
    if hover:
        b.bind("<Enter>", lambda e: b.configure(bg=hover) if str(b["state"]) == "normal" else None)
        b.bind("<Leave>", lambda e: b.configure(bg=bg) if str(b["state"]) == "normal" else None)
    return b


def make_clickable(widget, cb):
    widget.bind("<Button-1>", lambda e: cb())
    try:
        widget.configure(cursor="hand2")
    except tk.TclError:
        pass
    for child in widget.winfo_children():
        make_clickable(child, cb)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SEO Auditor — Bulk Edition")
        self.geometry("1060x760")
        self.minsize(840, 600)
        self.configure(bg=BG)

        self.sites = []
        self.view = None
        self.filter = "ALL"
        self.trimmed = False
        self.hint_on = True
        self.msg_labels = []
        self.sol_labels = []
        self.ph_lbl = None
        self.q = queue.Queue()

        # ---------- Header ----------
        head = tk.Frame(self, bg=HEADER_BG)
        head.pack(fill="x")
        tk.Label(head, text="SEO Auditor", bg=HEADER_BG, fg="white",
                 font=(FONT, 21, "bold")).pack(anchor="w", padx=24, pady=(14, 0))
        tk.Label(head, text="Bulk Website Audit • by Shivam Digital Marketer",
                 bg=HEADER_BG, fg="#e0f2fe", font=(FONT, 9, "bold")).pack(anchor="w", padx=26, pady=(2, 14))

        # Warm amber accent ribbon bar
        tk.Frame(self, bg=HEADER_SUB, height=4).pack(fill="x")

        # ---------- Input Card ----------
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=24, pady=(14, 10))
        box = tk.Frame(bar, bg=CARD, highlightthickness=2, highlightbackground=BORDER)
        box.pack(side="left", fill="x", expand=True)
        self.url_text = tk.Text(box, height=3, font=(FONT, 11), relief="flat", bg=CARD, fg=MUTED,
                                insertbackground=HEADER_BG, wrap="word", padx=12, pady=8)
        self.url_text.pack(fill="x")
        self.url_text.insert("1.0", HINT)
        self.url_text.bind("<FocusIn>", self.on_focus_in)
        self.url_text.bind("<FocusOut>", self.on_focus_out)

        btn_col = tk.Frame(bar, bg=BG)
        btn_col.pack(side="left", padx=(12, 0), fill="y")
        self.btn = make_btn(btn_col, "Analyze", self.start, ACCENT, hover=ACCENT_HOVER, padx=26, pady=10, size=11)
        self.btn.pack(fill="x")
        self.clear_btn = make_btn(btn_col, "Clear", self.clear_inputs, BTN_SOFT, fg=HEADER_BG,
                                  hover=BTN_SOFT_HOVER, padx=14, pady=5, size=9)
        self.clear_btn.pack(fill="x", pady=(6, 0))

        # ---------- Audit type (page vs blog) ----------
        self.mode = "page"
        moderow = tk.Frame(self, bg=BG)
        moderow.pack(fill="x", padx=24, pady=(0, 10))
        tk.Label(moderow, text="Audit Type:", bg=BG, fg=HEADER_BG, font=(FONT, 10, "bold")).pack(side="left")
        self.mode_btns = {}
        for key, label in (("page", "Service / Website Page"), ("blog", "Blog Post")):
            b = tk.Button(moderow, text=label, relief="flat", bd=0, cursor="hand2",
                          font=(FONT, 9, "bold"), padx=14, pady=6, command=lambda k=key: self.set_mode(k))
            b.pack(side="left", padx=(8, 0))
            self.mode_btns[key] = b
        self.mode_hint = tk.Label(moderow, text="", bg=BG, fg=MUTED, font=(FONT, 9))
        self.mode_hint.pack(side="left", padx=12)
        self.style_modes()

        # ---------- Optional target keyword ----------
        kwrow = tk.Frame(self, bg=BG)
        kwrow.pack(fill="x", padx=24, pady=(0, 12))
        tk.Label(kwrow, text="Target Keyword:", bg=BG, fg=HEADER_BG,
                 font=(FONT, 10, "bold")).pack(side="left")
        kwbox = tk.Frame(kwrow, bg=CARD, highlightthickness=2, highlightbackground=BORDER)
        kwbox.pack(side="left", padx=(8, 12))
        self.kw_var = tk.StringVar()
        tk.Entry(kwbox, textvariable=self.kw_var, font=(FONT, 10), relief="flat", bg=CARD, fg=TEXT,
                 insertbackground=HEADER_BG, width=32).pack(padx=8, pady=5)
        tk.Label(kwrow, text="Optional — checks title, H1, meta description, URL & first 100 words",
                 bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="left")

        # ---------- Body ----------
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=24, pady=(0, 20))

        # Left: Score & Summary Card
        left = tk.Frame(body, bg=CARD, highlightthickness=2, highlightbackground=BORDER, width=265)
        left.pack(side="left", fill="y", padx=(0, 16))
        left.pack_propagate(False)
        tk.Frame(left, bg=HEADER_BG, height=5).pack(fill="x")

        self.score_title = tk.Label(left, text="SEO SCORE", bg=CARD, fg=HEADER_BG, font=(FONT, 9, "bold"))
        self.score_title.pack(pady=(12, 2))
        self.ring = tk.Canvas(left, width=176, height=176, bg=CARD, highlightthickness=0)
        self.ring.pack()
        self.site_lbl = tk.Label(left, text="", bg=CARD, fg=MUTED, font=(FONT, 9), wraplength=225)
        self.site_lbl.pack(pady=(2, 8))

        self.counts = {}
        for key in ("FAIL", "WARN", "PASS"):
            main, light, bdr, label = COL[key]
            row = tk.Frame(left, bg=light, highlightthickness=1, highlightbackground=bdr)
            row.pack(fill="x", padx=16, pady=3)
            tk.Label(row, text=label, bg=light, fg=main,
                     font=(FONT, 10, "bold"), width=6, anchor="w").pack(side="left", padx=(10, 0), pady=5)
            lbl = tk.Label(row, text="0", bg=light, fg=main, font=(FONT, 11, "bold"))
            lbl.pack(side="right", padx=12)
            self.counts[key] = lbl

        self.copy_all_btn = make_btn(left, "Copy All Reports", self.copy_all, "#d97706", fg="white",
                                     hover="#b45309", padx=12, pady=9, size=10)
        self.copy_all_btn.pack(side="bottom", fill="x", padx=16, pady=(4, 14))
        self.copy_btn = make_btn(left, "Copy Report", self.copy_report, "#0284c7", fg="white",
                                 hover="#0369a1", padx=12, pady=8, size=10)
        self.copy_btn.pack(side="bottom", fill="x", padx=16, pady=(8, 4))

        # Right: Tabs + Filter Chips + Results List
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        self.tabs = tk.Frame(right, bg=BG)
        self.tabs.pack(fill="x", pady=(0, 8))
        self.tab_btns = {}

        self.chips_frame = tk.Frame(right, bg=BG)
        self.chips = {}
        for key, label in (("ALL", "All"), ("FAIL", "Failed"), ("WARN", "Warnings"), ("PASS", "Passed")):
            c = tk.Button(self.chips_frame, text=label, relief="flat", bd=0, cursor="hand2",
                          font=(FONT, 10, "bold"), padx=14, pady=6,
                          command=lambda k=key: self.set_filter(k))
            c.pack(side="left", padx=(0, 8))
            self.chips[key] = c

        self.wrap = tk.Frame(right, bg=BG)
        self.wrap.pack(fill="both", expand=True)
        self.cv = tk.Canvas(self.wrap, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(self.wrap, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.list = tk.Frame(self.cv, bg=BG)
        self.win = self.cv.create_window((0, 0), window=self.list, anchor="nw")
        self.list.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", self.on_resize)
        self.bind_all("<MouseWheel>", lambda e: self.cv.yview_scroll(int(-e.delta / 120), "units"))

        self.draw_ring(None)
        self.style_chips()
        self.placeholder("Add website URLs above and hit Analyze to view SEO report & solutions")

    # ---------- Input hint & clear ----------
    def on_focus_in(self, _=None):
        if self.hint_on:
            self.url_text.delete("1.0", "end")
            self.url_text.configure(fg=TEXT)
            self.hint_on = False

    def on_focus_out(self, _=None):
        if not self.url_text.get("1.0", "end").strip():
            self.url_text.delete("1.0", "end")
            self.url_text.insert("1.0", HINT)
            self.url_text.configure(fg=MUTED)
            self.hint_on = True

    def set_mode(self, key):
        self.mode = key
        self.style_modes()

    def style_modes(self):
        for k, b in self.mode_btns.items():
            if k == self.mode:
                b.configure(bg=ACCENT, fg="white", activebackground=ACCENT_HOVER, activeforeground="white")
            else:
                b.configure(bg=BTN_SOFT, fg=HEADER_BG, activebackground=BTN_SOFT_HOVER, activeforeground=HEADER_BG)
        self.mode_hint.configure(text=(
            "Full audit, including robots.txt and sitemap.xml" if self.mode == "page"
            else "Skips robots.txt & sitemap (site-wide). Adds author, date, Article schema and link checks"))

    def clear_inputs(self):
        self.url_text.delete("1.0", "end")
        self.url_text.insert("1.0", HINT)
        self.url_text.configure(fg=MUTED)
        self.hint_on = True
        self.kw_var.set("")

    # ---------- Helpers ----------
    def on_resize(self, e):
        self.cv.itemconfigure(self.win, width=e.width)
        for lbl in self.msg_labels:
            lbl.configure(wraplength=max(200, e.width - 240))
        for lbl in self.sol_labels:
            lbl.configure(wraplength=max(220, e.width - 110))

    def draw_ring(self, pct):
        c = self.ring
        c.delete("all")
        c.create_oval(14, 14, 162, 162, outline="#e0f2fe", width=15)
        if pct is None:
            c.create_text(88, 88, text="--", font=(FONT, 30, "bold"), fill="#94a3b8")
            return
        color = score_color(pct)
        c.create_arc(14, 14, 162, 162, start=90, extent=-min(pct, 99.99) * 3.6,
                     style="arc", outline=color, width=15)
        c.create_text(88, 81, text=f"{pct}", font=(FONT, 34, "bold"), fill=color)
        c.create_text(88, 119, text="out of 100", font=(FONT, 9, "bold"), fill=MUTED)

    def set_counts(self, totals):
        for key, lbl in self.counts.items():
            lbl.configure(text=str(totals.get(key, 0)))

    def style_chips(self):
        chip_colors = {
            "ALL": (HEADER_BG, "white", BTN_SOFT, HEADER_BG),
            "FAIL": (COL["FAIL"][0], "white", COL["FAIL"][1], COL["FAIL"][0]),
            "WARN": (COL["WARN"][0], "white", COL["WARN"][1], COL["WARN"][0]),
            "PASS": (COL["PASS"][0], "white", COL["PASS"][1], COL["PASS"][0]),
        }
        for key, b in self.chips.items():
            act_bg, act_fg, idle_bg, idle_fg = chip_colors[key]
            if key == self.filter:
                b.configure(bg=act_bg, fg=act_fg, activebackground=act_bg, activeforeground=act_fg)
            else:
                b.configure(bg=idle_bg, fg=idle_fg, activebackground=BTN_SOFT_HOVER, activeforeground=idle_fg)

    def build_tabs(self):
        for w in self.tabs.winfo_children():
            w.destroy()
        self.tab_btns = {}
        items = [("ov", "Overview")]
        for i, s in enumerate(self.sites):
            d = domain_of(s["url"])
            d = d if len(d) <= 18 else d[:17] + "\u2026"
            items.append((i, f"{d}  {'!' if s['error'] else score_of(s['results'])}"))
        for key, text in items:
            b = tk.Button(self.tabs, text=text, relief="flat", bd=0, cursor="hand2",
                          font=(FONT, 10, "bold"), padx=14, pady=7,
                          command=(self.show_overview if key == "ov" else (lambda i=key: self.open_site(i))))
            b.pack(side="left", padx=(0, 6))
            self.tab_btns[key] = b
        self.style_tabs()

    def style_tabs(self):
        active = "ov" if self.view is None else self.view
        for key, b in self.tab_btns.items():
            if key == active:
                b.configure(bg=HEADER_BG, fg="white", activebackground=HEADER_BG, activeforeground="white")
            else:
                b.configure(bg=BTN_SOFT, fg=HEADER_BG, activebackground=BTN_SOFT_HOVER, activeforeground=HEADER_BG)

    def clear_list(self):
        for w in self.list.winfo_children():
            w.destroy()
        self.msg_labels = []
        self.sol_labels = []
        self.ph_lbl = None
        self.cv.update_idletasks()
        self.cv.yview_moveto(0)

    def placeholder(self, text):
        self.clear_list()
        card = tk.Frame(self.list, bg=CARD, highlightthickness=2, highlightbackground=BORDER)
        card.pack(fill="x", pady=30, padx=6)
        self.ph_lbl = tk.Label(card, text=text, bg=CARD, fg=MUTED, font=(FONT, 11, "bold"), wraplength=600)
        self.ph_lbl.pack(pady=44, padx=20)

    # ---------- Views ----------
    def show_overview(self):
        self.view = None
        self.style_tabs()
        self.chips_frame.pack_forget()
        ok = [s for s in self.sites if not s["error"]]
        totals = {"FAIL": 0, "WARN": 0, "PASS": 0}
        for s in ok:
            for k, v in counts_of(s["results"]).items():
                totals[k] += v
        self.score_title.configure(text="AVERAGE SCORE")
        self.draw_ring(round(sum(score_of(s["results"]) for s in ok) / len(ok)) if ok else None)
        self.site_lbl.configure(text=f"{len(self.sites)} website{'s' if len(self.sites) != 1 else ''} audited")
        self.set_counts(totals)

        self.clear_list()
        if self.trimmed:
            tk.Label(self.list, text=f"Only the first {MAX_URLS} URLs were audited.", bg=BG,
                     fg=COL["WARN"][0], font=(FONT, 9, "bold")).pack(anchor="w", pady=(0, 6))
        for i, s in enumerate(self.sites):
            err = s["error"]
            pct = None if err else score_of(s["results"])
            color = COL["FAIL"][0] if err else score_color(pct)
            card = tk.Frame(self.list, bg=CARD, highlightthickness=2, highlightbackground=BORDER)
            card.pack(fill="x", pady=5, padx=(0, 6))
            tk.Frame(card, bg=color, width=8).pack(side="left", fill="y")
            mid = tk.Frame(card, bg=CARD)
            mid.pack(side="left", fill="x", expand=True, padx=16, pady=12)
            tk.Label(mid, text=domain_of(s["url"]), bg=CARD, fg=TEXT, font=(FONT, 12, "bold")).pack(anchor="w")
            if err:
                detail = err
            else:
                n = counts_of(s["results"])
                prefix = "Blog post  •  " if (s.get("meta") or {}).get("mode") == "blog" else ""
                detail = prefix + f"{n['FAIL']} failed  •  {n['WARN']} warnings  •  {n['PASS']} passed"
            tk.Label(mid, text=detail, bg=CARD, fg=MUTED, font=(FONT, 9, "bold"), justify="left",
                     wraplength=460).pack(anchor="w", pady=(3, 0))
            side = tk.Frame(card, bg=CARD)
            side.pack(side="right", padx=20)
            tk.Label(side, text="--" if err else str(pct), bg=CARD, fg=color,
                     font=(FONT, 22, "bold")).pack()
            tk.Label(side, text="View details \u203a", bg=CARD, fg=HEADER_BG, font=(FONT, 9, "bold")).pack()
            make_clickable(card, lambda i=i: self.open_site(i))

    def open_site(self, i):
        self.view = i
        self.filter = "ALL"
        self.style_tabs()
        self.style_chips()
        s = self.sites[i]
        self.score_title.configure(text="SEO SCORE")
        final = (s.get("meta") or {}).get("final_url", "")
        shown = s["url"]
        if final and final.rstrip("/") != s["url"].rstrip("/"):
            shown = f"{s['url']}\n\u2192 audited: {final}"
        self.site_lbl.configure(text=shown)
        if s["error"]:
            self.chips_frame.pack_forget()
            self.draw_ring(None)
            self.set_counts({})
            self.placeholder(s["error"])
            return
        self.chips_frame.pack(fill="x", pady=(0, 10), before=self.wrap)
        self.draw_ring(score_of(s["results"]))
        self.set_counts(counts_of(s["results"]))
        self.render()

    def set_filter(self, key):
        self.filter = key
        self.style_chips()
        self.render()

    def toggle_solution(self, sol_box, btn):
        if sol_box.winfo_ismapped():
            sol_box.pack_forget()
            btn.configure(text="Solution", bg="#e0f2fe", fg="#0369a1")
        else:
            sol_box.pack(fill="x", padx=(14, 14), pady=(0, 12))
            btn.configure(text="Hide Solution", bg="#0369a1", fg="white")

    def render(self):
        self.clear_list()
        site = self.sites[self.view]
        results = site["results"]
        items = sorted(results, key=lambda x: ORDER[x[0]])
        if self.filter != "ALL":
            items = [i for i in items if i[0] == self.filter]
        msg_wl = max(200, self.cv.winfo_width() - 240)
        sol_wl = max(220, self.cv.winfo_width() - 110)

        # ---- Card showing exactly what the tool read from the page ----
        meta = site.get("meta") or {}
        snap = tk.Frame(self.list, bg=BTN_SOFT, highlightthickness=1, highlightbackground=BORDER)
        snap.pack(fill="x", pady=(0, 8), padx=(0, 6))
        tk.Frame(snap, bg=HEADER_BG, width=7).pack(side="left", fill="y")
        box = tk.Frame(snap, bg=BTN_SOFT)
        box.pack(side="left", fill="both", expand=True, padx=12, pady=8)
        tk.Label(box, text="AUDITED PAGE", bg=BTN_SOFT, fg=HEADER_BG, font=(FONT, 8, "bold")).pack(anchor="w")
        words_n = meta.get("words", 0)
        read = f" (~{max(1, round(words_n / 200))} min read)" if meta.get("mode") == "blog" else ""
        rows = [("URL", meta.get("final_url") or site["url"]),
                ("Audit type", MODES.get(meta.get("mode"), MODES["page"])),
                ("Title", meta.get("title") or "(none)"),
                ("H1", meta.get("h1") or "(none)"),
                ("Meta description", meta.get("desc") or "(missing)"),
                ("Content", f"{words_n} words{read}, {meta.get('images', 0)} image{'s' if meta.get('images', 0) != 1 else ''}")]
        for key, val in rows:
            line = tk.Frame(box, bg=BTN_SOFT)
            line.pack(fill="x", pady=1)
            tk.Label(line, text=key + ":", bg=BTN_SOFT, fg=MUTED, font=(FONT, 9, "bold"),
                     width=16, anchor="nw").pack(side="left", anchor="n")
            v = tk.Label(line, text=val, bg=BTN_SOFT, fg=TEXT, font=(FONT, 9), justify="left",
                         anchor="w", wraplength=msg_wl)
            v.pack(side="left", fill="x", expand=True)
            self.msg_labels.append(v)

        if not items:
            tk.Label(self.list, text="Nothing in this category", bg=BG, fg=MUTED,
                     font=(FONT, 12)).pack(pady=40)
            return

        for status, msg in items:
            main, light, bdr, label = COL[status]
            outer = tk.Frame(self.list, bg=CARD, highlightthickness=1, highlightbackground=bdr)
            outer.pack(fill="x", pady=4, padx=(0, 6))
            tk.Frame(outer, bg=main, width=7).pack(side="left", fill="y")

            right_col = tk.Frame(outer, bg=CARD)
            right_col.pack(side="left", fill="both", expand=True)

            top_row = tk.Frame(right_col, bg=CARD)
            top_row.pack(fill="x")

            tk.Label(top_row, text=label, bg=light, fg=main, font=(FONT, 9, "bold"),
                     width=6, pady=5).pack(side="left", padx=(12, 10), pady=12)

            lbl = tk.Label(top_row, text=msg, bg=CARD, fg=TEXT, font=(FONT, 10),
                           justify="left", anchor="w", wraplength=msg_wl)
            lbl.pack(side="left", fill="x", expand=True, pady=12, padx=(0, 10))
            self.msg_labels.append(lbl)

            if status in ("FAIL", "WARN"):
                sol_box = tk.Frame(right_col, bg="#f0fdf4", highlightthickness=1, highlightbackground="#86efac")
                tk.Label(sol_box, text="Solution:", bg="#f0fdf4", fg="#166534",
                         font=(FONT, 9, "bold")).pack(anchor="w", padx=10, pady=(6, 0))
                sol_lbl = tk.Label(sol_box, text=get_solution(status, msg), bg="#f0fdf4", fg="#14532d",
                                   font=(FONT, 9), justify="left", anchor="w", wraplength=sol_wl)
                sol_lbl.pack(anchor="w", padx=10, pady=(2, 8))
                self.sol_labels.append(sol_lbl)

                sol_btn = tk.Button(top_row, text="Solution", relief="flat", bd=0, cursor="hand2",
                                    bg="#e0f2fe", fg="#0369a1", activebackground="#bae6fd",
                                    activeforeground="#0369a1", font=(FONT, 9, "bold"),
                                    padx=10, pady=5)
                sol_btn.configure(command=lambda sb=sol_box, b=sol_btn: self.toggle_solution(sb, b))
                sol_btn.pack(side="right", padx=(0, 12), pady=12)

    # ---------- Actions ----------
    def start(self):
        raw = "" if self.hint_on else self.url_text.get("1.0", "end")
        urls = parse_urls(raw)
        if not urls:
            self.placeholder("Please enter at least one website URL")
            return
        self.trimmed = len(urls) > MAX_URLS
        urls = urls[:MAX_URLS]
        if self.mode == "page" and all(detect_mode(u, self.mode) == "blog" for u in urls):
            self.set_mode("blog")
        self.url_text.delete("1.0", "end")
        self.url_text.insert("1.0", "\n".join(urls))
        self.hint_on = False
        self.url_text.configure(fg=TEXT)
        self.btn.configure(text="Analyzing...", state="disabled", bg="#5eead4")
        self.tabs.pack_forget()
        self.chips_frame.pack_forget()
        self.tabs.pack(fill="x", pady=(0, 8), before=self.wrap)
        for w in self.tabs.winfo_children():
            w.destroy()
        self.sites = []
        self.view = None
        self.draw_ring(None)
        self.set_counts({})
        self.site_lbl.configure(text="")
        self.placeholder(f"Analyzing {len(urls)} website{'s' if len(urls) != 1 else ''}, please wait...")
        keyword = self.kw_var.get().strip()
        threading.Thread(target=self.worker, args=(urls, keyword, self.mode), daemon=True).start()
        self.after(100, self.poll)

    def worker(self, urls, keyword, mode):
        out = [None] * len(urls)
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
                self.q.put(("progress", done, len(urls)))
        mark_duplicates(out)
        self.q.put(("done", out))

    def poll(self):
        finished = False
        try:
            while True:
                msg = self.q.get_nowait()
                if msg[0] == "progress":
                    self.progress(msg[1], msg[2])
                else:
                    self.done(msg[1])
                    finished = True
        except queue.Empty:
            pass
        if not finished:
            self.after(100, self.poll)

    def progress(self, done, total):
        if self.ph_lbl is not None and self.ph_lbl.winfo_exists():
            self.ph_lbl.configure(text=f"Analyzing... {done} of {total} done")

    def done(self, out):
        self.btn.configure(text="Analyze", state="normal", bg=ACCENT)
        self.sites = out
        self.build_tabs()
        if len(out) == 1:
            self.open_site(0)
        else:
            self.show_overview()

    # ---------- Copy ----------
    def flash(self, btn, text, bg, fg, restore, orig_bg, orig_fg):
        btn.configure(text=text, state="disabled", bg=bg, fg=fg, disabledforeground=fg)
        self.after(1600, lambda: btn.configure(text=restore, state="normal", bg=orig_bg, fg=orig_fg))

    def copy_text(self, text, btn, restore, orig_bg, orig_fg):
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update()
            self.flash(btn, "Copied \u2713", COL["PASS"][1], COL["PASS"][0], restore, orig_bg, orig_fg)
        except tk.TclError:
            self.flash(btn, "Copy failed", COL["FAIL"][1], COL["FAIL"][0], restore, orig_bg, orig_fg)

    def copy_report(self):
        orig_bg, orig_fg = "#0284c7", "white"
        if not self.sites:
            self.flash(self.copy_btn, "Run a check first", COL["WARN"][1], COL["WARN"][0], "Copy Report", orig_bg, orig_fg)
            return
        if self.view is None:
            return self.copy_all(self.copy_btn, "Copy Report", orig_bg, orig_fg)
        s = self.sites[self.view]
        if s["error"]:
            self.flash(self.copy_btn, "Nothing to copy", COL["WARN"][1], COL["WARN"][0], "Copy Report", orig_bg, orig_fg)
            return
        self.copy_text(build_report(s["url"], s["results"], mode=(s.get("meta") or {}).get("mode")), self.copy_btn, "Copy Report", orig_bg, orig_fg)

    def copy_all(self, btn=None, restore="Copy All Reports", orig_bg="#d97706", orig_fg="white"):
        btn = btn or self.copy_all_btn
        if not self.sites:
            self.flash(btn, "Run a check first", COL["WARN"][1], COL["WARN"][0], restore, orig_bg, orig_fg)
            return
        self.copy_text(build_bulk_report(self.sites), btn, restore, orig_bg, orig_fg)


if __name__ == "__main__":
    App().mainloop()
