"""
tasks.py — SEO task board for the Bigul evaluator.

Turns each page's audit into a trackable, prioritised, page-wise task list,
shows what this tool automates vs what the marketer must do manually, persists
status to disk (task_store.json) so progress survives across runs, and exports
a Task Report (Excel + Markdown) for the manager.
"""

import io
import os
import json
import hashlib
import pandas as pd

_DIR = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(_DIR, "task_store.json")

# --------------------------------------------------------------------------- #
# Coverage matrix — what a marketer should do, and what this tool covers
# --------------------------------------------------------------------------- #
COVERAGE = [
    ("Technical on-page (title, meta, headings, canonical, robots, alt, words)",
     "Auto — crawl + on-page checks", "Implement the fixes in the CMS", "P0"),
    ("Page speed & Core Web Vitals (LCP / INP / CLS)",
     "Auto — PageSpeed / CrUX API", "Dev work to actually fix them", "P0"),
    ("Indexation, sitemap, robots directives",
     "Partial — crawl reads robots/canonical", "Search Console checks + submit sitemap", "P0"),
    ("Structured data / schema (Article, FAQ, Breadcrumb)",
     "Auto — detects; AI suggests markup", "Add the markup in the CMS", "P1"),
    ("Keyword research & gap analysis",
     "Auto — DataForSEO Labs (domain / page / true-gap)", "Final keyword pick & intent call", "P0"),
    ("Competitor discovery",
     "Auto — DataForSEO competitors", "Interpret & shortlist who to chase", "P1"),
    ("SERP analysis for a target keyword",
     "Auto — DataForSEO SERP", "Reverse-engineer & write the better page", "P1"),
    ("Content depth, quality & E-E-A-T (YMYL finance)",
     "AI suggests improvements", "Write content, add SEBI-RA attribution", "P0"),
    ("Title / meta / H1 optimisation",
     "Auto — AI gives ranked copy-ready options", "Choose one & publish it", "P0"),
    ("Internal linking",
     "Not yet automated", "Add contextual links from related pages", "P1"),
    ("Backlinks / authority / digital PR",
     "Needs DataForSEO Backlinks subscription", "Link building, data studies, outreach", "P1"),
    ("Conversion — CTAs, lead capture, calculators",
     "Not automated", "Design stage-matched CTAs & lead magnets", "P0"),
    ("Search Console / Analytics monitoring",
     "Not integrated", "Track impressions, clicks, CTR, conversions", "P1"),
    ("Rank tracking over time",
     "Partial — re-run ranked keywords", "Set a monthly tracking cadence", "P2"),
]


def coverage_df():
    return pd.DataFrame(
        COVERAGE,
        columns=["Activity", "What this tool does", "Manual work required", "Priority"])


# --------------------------------------------------------------------------- #
# Standard manual tasks the tool cannot detect (added to every page)
# --------------------------------------------------------------------------- #
_MANUAL_TASKS = [
    ("E-E-A-T / Trust", "Confirm SEBI-RA author attribution, bio, disclaimers, dated figures", "P0", "Content"),
    ("Internal linking", "Add 3–5 contextual internal links from related pages to this URL", "P1", "Content"),
    ("Conversion", "Add a funnel-stage-matched CTA / lead capture to this page", "P0", "Marketing"),
    ("Authority", "Plan 1 link / digital-PR asset supporting this page's cluster", "P1", "Marketing"),
    ("Monitoring", "Add this URL to Search Console tracking (impressions / clicks / CTR)", "P1", "Marketing"),
]

_PRIO_RANK = {"P0": 0, "P1": 1, "P2": 2}
DISPLAY_COLS = ["priority", "area", "task", "detected_by", "coverage",
                "owner", "effort", "impact", "status", "notes"]
_ALL_COLS = ["key", "page"] + DISPLAY_COLS + ["detail", "fix"]


def _key(page, area, task):
    return hashlib.md5(f"{page}|{area}|{task}".encode()).hexdigest()[:10]


def _detected_by(source, area):
    a = (area or "").lower()
    if source == "AI":
        return "AI (Claude)"
    if any(w in a for w in ("speed", "cwv", "vital", "performance")):
        return "PageSpeed/CrUX"
    return "Crawl"


def build_tasks(url, issues, ai=None):
    """Audit issues + standard manual items -> trackable page-wise tasks."""
    out = []
    for i in issues:
        area = i.get("category") or "On-page"
        task = i.get("title") or ""
        out.append({
            "key": _key(url, area, task), "page": url,
            "priority": i.get("severity", "P2"), "area": area, "task": task,
            "detected_by": _detected_by(i.get("source"), area), "coverage": "Auto-detected",
            "owner": i.get("owner", ""), "effort": i.get("effort", ""),
            "impact": i.get("expected_impact", ""), "status": "Todo", "notes": "",
            "detail": i.get("current_state", ""),
            "fix": " | ".join(i.get("steps", []) or []),
        })
    for area, task, prio, owner in _MANUAL_TASKS:
        out.append({
            "key": _key(url, area, task), "page": url,
            "priority": prio, "area": area, "task": task,
            "detected_by": "Manual", "coverage": "Manual (not auto-detected)",
            "owner": owner, "effort": "", "impact": "", "status": "Todo", "notes": "",
            "detail": "", "fix": "",
        })
    out.sort(key=lambda t: (_PRIO_RANK.get(t["priority"], 9), t["area"]))
    return out


# --------------------------------------------------------------------------- #
# persistence
# --------------------------------------------------------------------------- #
def load_store():
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_store(store):
    try:
        with open(STORE, "w", encoding="utf-8") as f:
            json.dump(store, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def merge_page(url, fresh):
    """Upsert fresh tasks, preserving status/notes of any task already tracked."""
    store = load_store()
    prev = {t.get("key"): t for t in store.get(url, [])}
    for t in fresh:
        old = prev.get(t["key"])
        if old:
            t["status"] = old.get("status", t["status"])
            t["notes"] = old.get("notes", t["notes"])
    store[url] = fresh
    save_store(store)
    return fresh


def set_page_tasks(url, tlist):
    store = load_store()
    store[url] = tlist
    save_store(store)


def apply_updates(updates: dict):
    """updates = {key: {'status':..., 'notes':...}} applied across all pages."""
    store = load_store()
    for ts in store.values():
        for t in ts:
            u = updates.get(t.get("key"))
            if u:
                if "status" in u:
                    t["status"] = u["status"]
                if "notes" in u:
                    t["notes"] = u["notes"]
    save_store(store)


def bulk_set_status(keys, status: str):
    """Set status for many tasks at once (bulk action)."""
    ks = set(keys)
    store = load_store()
    for ts in store.values():
        for t in ts:
            if t.get("key") in ks:
                t["status"] = status
    save_store(store)


def progress(tlist):
    total = len(tlist)
    done = sum(1 for t in tlist if t.get("status") == "Done")
    return done, total, (done / total * 100 if total else 0)


def page_progress():
    store = load_store()
    rows = []
    for url, ts in store.items():
        done = sum(1 for t in ts if t.get("status") == "Done")
        rows.append({
            "page": url, "done": done, "total": len(ts),
            "pct": round(done / len(ts) * 100) if ts else 0,
            "P0_open": sum(1 for t in ts
                           if t.get("priority") == "P0" and t.get("status") != "Done"),
        })
    return pd.DataFrame(rows).sort_values("pct") if rows else pd.DataFrame()


def all_tasks():
    store = load_store()
    out = []
    for ts in store.values():
        out.extend(ts)
    return out


# --------------------------------------------------------------------------- #
# export
# --------------------------------------------------------------------------- #
def tasks_df(tlist, display_only=False):
    df = pd.DataFrame(tlist)
    cols = DISPLAY_COLS if display_only else _ALL_COLS
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    return df[cols]


def to_excel_bytes(tlist):
    df = tasks_df(tlist)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        (df if not df.empty else pd.DataFrame([{"info": "no tasks"}])).to_excel(
            xw, sheet_name="Task Report", index=False)
        if not df.empty:
            (df.groupby(["priority", "status"]).size().reset_index(name="count")
             ).to_excel(xw, sheet_name="Summary", index=False)
        coverage_df().to_excel(xw, sheet_name="Tool Coverage", index=False)
    return buf.getvalue()


def to_markdown(tlist, title="SEO Task Report"):
    df = tasks_df(tlist)
    if df.empty:
        return f"# {title}\n\n_No tasks._"
    done = int((df["status"] == "Done").sum())
    lines = [f"# {title}", "", f"_{len(df)} tasks · {done} done · {len(df) - done} open_", ""]
    for prio in ["P0", "P1", "P2"]:
        sub = df[df["priority"] == prio]
        if sub.empty:
            continue
        lines.append(f"## {prio}")
        for _, r in sub.iterrows():
            box = "x" if r["status"] == "Done" else " "
            lines.append(f"- [{box}] **{r['area']}** — {r['task']} "
                         f"_({r['detected_by']} · {r['owner'] or '—'} · {r['status']})_")
        lines.append("")
    return "\n".join(lines)
