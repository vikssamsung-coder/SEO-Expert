"""
dataforseo.py — live DataForSEO provider (paid).

Returns an external-bundle-shaped dict that merges into bundle.build_bundle():
  { backlinks, keyword_gaps, link_gaps, competitors, serp, pages:[{url,onpage}] }

Each endpoint is a paid call, so fetch_all only calls the selections requested.
All parsing is defensive (.get everywhere) so a partial/unexpected response
degrades to empty rather than crashing the audit. Auth = HTTP Basic with
DATAFORSEO_LOGIN / DATAFORSEO_PASSWORD from the environment.
"""

import os
import requests
from urllib.parse import urlparse

BASE = "https://api.dataforseo.com/v3"
TIMEOUT = 120
_COST_ACCUM = 0.0


def _reset_cost():
    global _COST_ACCUM
    _COST_ACCUM = 0.0


def _auth():
    return (os.environ.get("DATAFORSEO_LOGIN", ""), os.environ.get("DATAFORSEO_PASSWORD", ""))


def _b64() -> str:
    """Ready-made base64 of 'login:password' from the API Access page (optional)."""
    v = os.environ.get("DATAFORSEO_B64", "").strip()
    if v.lower().startswith("basic "):
        v = v[6:].strip()
    return v


def have_creds() -> bool:
    if _b64():
        return True
    l, p = _auth()
    return bool(l and p)


def domain_of(url: str) -> str:
    return urlparse(url).netloc.replace("www.", "")


def _post(path: str, payload: list) -> list:
    b = _b64()
    if b:                       # exact base64 token -> zero chance of a typo
        headers, auth = {"Authorization": "Basic " + b}, None
    else:                       # requests base64-encodes login:password for us
        headers, auth = None, _auth()
    r = requests.post(f"{BASE}{path}", json=payload, headers=headers, auth=auth, timeout=TIMEOUT)
    r.raise_for_status()
    j = r.json() or {}
    global _COST_ACCUM
    try:
        _COST_ACCUM += float(j.get("cost") or 0)
    except (TypeError, ValueError):
        pass
    tasks = j.get("tasks") or []
    if not tasks:
        return []
    return tasks[0].get("result") or []


# --------------------------------------------------------------------------- #
# 1. backlinks & authority gap
# --------------------------------------------------------------------------- #
def fetch_backlinks(domain: str) -> dict:
    res = _post("/backlinks/summary/live", [{"target": domain, "backlinks_status_type": "live"}])
    if not res:
        return {}
    r = res[0]
    return {"source": "dataforseo", "rank": r.get("rank"),
            "referring_domains": r.get("referring_domains"),
            "backlinks": r.get("backlinks"), "broken_backlinks": r.get("broken_backlinks"),
            "spam_score": r.get("backlinks_spam_score")}


def fetch_backlinks_gap(target: str, competitors: list) -> dict:
    out = {target: fetch_backlinks(target), "competitors": {}}
    for c in competitors:
        out["competitors"][c] = fetch_backlinks(c)
    return out


# --------------------------------------------------------------------------- #
# 2. keyword research / gaps
#    target may be a bare domain (domain-level) OR an absolute page URL
#    (page-level) — DataForSEO Labs ranked_keywords accepts both.
# --------------------------------------------------------------------------- #
def _kw_row(kd, ki, kp, si, competitor):
    return {"keyword": kd.get("keyword"),
            "volume": ki.get("search_volume"),
            "difficulty": kp.get("keyword_difficulty"),
            "cpc": ki.get("cpc"),
            "competitor_rank": si.get("rank_group"),
            "competitor_url": si.get("url"),
            "our_rank": None,
            "competitor": competitor}


def fetch_ranked_keywords(target: str, location: str, language: str, limit: int = 60) -> list:
    """All keywords `target` ranks for. target = domain OR absolute page URL."""
    res = _post("/dataforseo_labs/google/ranked_keywords/live",
                [{"target": target, "location_name": location,
                  "language_name": language, "limit": limit}])
    items = res[0].get("items", []) if res else []
    gaps = []
    for it in items:
        kd = it.get("keyword_data", {}) or {}
        ki = kd.get("keyword_info", {}) or {}
        kp = kd.get("keyword_properties", {}) or {}
        si = (it.get("ranked_serp_element", {}) or {}).get("serp_item", {}) or {}
        gaps.append(_kw_row(kd, ki, kp, si, target))
    gaps.sort(key=lambda x: (x.get("volume") or 0), reverse=True)
    return gaps[:40]


def fetch_keyword_gap_true(competitor: str, our_target: str, location: str,
                           language: str, limit: int = 60) -> list:
    """True gap: keywords `competitor` ranks for but `our_target` does NOT
    (domain_intersection with intersections=False). Domain-level."""
    res = _post("/dataforseo_labs/google/domain_intersection/live",
                [{"target1": competitor, "target2": our_target,
                  "intersections": False, "location_name": location,
                  "language_name": language, "limit": limit}])
    items = res[0].get("items", []) if res else []
    gaps = []
    for it in items:
        kd = it.get("keyword_data", {}) or {}
        ki = kd.get("keyword_info", {}) or {}
        kp = kd.get("keyword_properties", {}) or {}
        si = (it.get("first_domain_serp_element", {}) or {}).get("serp_item", {}) or {}
        gaps.append(_kw_row(kd, ki, kp, si, competitor))
    gaps.sort(key=lambda x: (x.get("volume") or 0), reverse=True)
    return gaps[:40]


# --------------------------------------------------------------------------- #
# 3. competitor discovery + SERP
# --------------------------------------------------------------------------- #
def fetch_competitors(target: str, location: str, language: str, limit: int = 10) -> list:
    res = _post("/dataforseo_labs/google/competitors_domain/live",
                [{"target": target, "location_name": location,
                  "language_name": language, "limit": limit}])
    items = res[0].get("items", []) if res else []
    return [{"domain": it.get("domain"), "avg_position": it.get("avg_position"),
             "intersections": it.get("intersections")} for it in items]


def fetch_serp(keyword: str, location: str, language: str, top: int = 10) -> list:
    res = _post("/serp/google/organic/live/regular",
                [{"keyword": keyword, "location_name": location, "language_name": language}])
    out = []
    for it in (res[0].get("items", []) if res else []):
        if it.get("type") == "organic":
            out.append({"rank": it.get("rank_group"), "domain": it.get("domain"),
                        "title": it.get("title"), "url": it.get("url")})
        if len(out) >= top:
            break
    return out


# --------------------------------------------------------------------------- #
# 4. on-page depth for the current URL (instant)
# --------------------------------------------------------------------------- #
def fetch_onpage(url: str) -> dict:
    res = _post("/on_page/instant_pages", [{"url": url}])
    items = res[0].get("items", []) if res else []
    if not items:
        return {}
    checks = items[0].get("checks", {}) or {}
    problem_prefixes = ("no_", "is_", "duplicate", "broken", "high_", "low_",
                        "small_", "large_", "title_too", "irrelevant", "deprecated")
    failed = [k for k, v in checks.items() if v is True and k.startswith(problem_prefixes)]
    return {"source": "dataforseo", "checks_failed": sorted(failed)[:25],
            "duplicate_title": checks.get("duplicate_title"),
            "is_redirect": checks.get("is_redirect"),
            "redirect_chain": checks.get("redirect_chain"),
            "broken_resources": checks.get("broken_resources")}


# --------------------------------------------------------------------------- #
# orchestrator
# --------------------------------------------------------------------------- #
def fetch_all(url, target_domain, competitors, location, language, target_keyword, selections,
              kw_method="simple", kw_competitor=None, our_target=None):
    """selections: any of {'backlinks','keywords','competitors_serp','onpage'}.
    kw_method: 'simple' (competitor's ranked keywords; target may be domain or
    page URL) or 'true_gap' (competitor ranks, we don't — domain-level)."""
    _reset_cost()
    ext = {"backlinks": {}, "keyword_gaps": [], "link_gaps": [],
           "competitors": [], "serp": [], "pages": [], "_errors": {}}

    def guard(name, fn):
        try:
            return fn()
        except Exception as e:
            ext["_errors"][name] = f"{type(e).__name__}: {e}"
            return None

    if "backlinks" in selections:
        r = guard("backlinks", lambda: fetch_backlinks_gap(target_domain, competitors))
        if r:
            ext["backlinks"] = r
    if "keywords" in selections and (competitors or kw_competitor):
        comp = kw_competitor or competitors[0]
        ours = our_target or target_domain
        if kw_method == "true_gap":
            r = guard("keyword_gaps",
                      lambda: fetch_keyword_gap_true(comp, ours, location, language))
        else:
            r = guard("keyword_gaps",
                      lambda: fetch_ranked_keywords(comp, location, language))
        if r:
            ext["keyword_gaps"] = r
    if "competitors_serp" in selections:
        r = guard("competitors", lambda: fetch_competitors(target_domain, location, language))
        if r:
            ext["competitors"] = r
        if target_keyword:
            s = guard("serp", lambda: fetch_serp(target_keyword, location, language))
            if s:
                ext["serp"] = s
    if "onpage" in selections:
        o = guard("onpage", lambda: fetch_onpage(url))
        if o:
            ext["pages"] = [{"url": url, "onpage": o}]
    ext["_cost"] = round(_COST_ACCUM, 6)
    return ext
