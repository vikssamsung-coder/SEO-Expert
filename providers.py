"""
providers.py — free Google signal providers for the SEO Evaluator.

  * PageSpeed Insights (Lighthouse lab scores + speed opportunities)  -> source "psi"
  * Chrome UX Report (real-user field Core Web Vitals at p75)         -> source "crux"

Both need a single GOOGLE_API_KEY (PageSpeed Insights API + Chrome UX Report API
enabled). Every function degrades gracefully: no key or any error returns an
{"available": False} block so the audit still runs without these numbers.

Per the core design rule, these own the NUMBERS; Claude only interprets them.
"""

import os
import requests

PSI_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
CRUX_URL = "https://chromeuxreport.googleapis.com/v1/records:queryRecord"
TIMEOUT = 60


def _key():
    return os.environ.get("GOOGLE_API_KEY", "")


# --------------------------------------------------------------------------- #
# PageSpeed Insights (lab)
# --------------------------------------------------------------------------- #
def fetch_psi(url: str, strategy: str = "mobile") -> dict:
    if not _key():
        return {"source": "psi", "available": False, "reason": "no GOOGLE_API_KEY"}
    try:
        params = [("url", url), ("key", _key()), ("strategy", strategy)]
        for c in ("performance", "seo", "accessibility", "best-practices"):
            params.append(("category", c))
        r = requests.get(PSI_URL, params=params, timeout=TIMEOUT)
        r.raise_for_status()
        return normalize_psi(r.json())
    except Exception as e:
        return {"source": "psi", "available": False, "reason": f"{type(e).__name__}: {e}"}


def normalize_psi(data: dict) -> dict:
    lh = data.get("lighthouseResult", {})
    cats = lh.get("categories", {})
    audits = lh.get("audits", {})

    def score(name):
        s = cats.get(name, {}).get("score")
        return round(s * 100) if isinstance(s, (int, float)) else None

    def disp(name):
        return audits.get(name, {}).get("displayValue", "")

    opportunities = []
    for a in audits.values():
        det = a.get("details", {}) or {}
        saved = det.get("overallSavingsMs")
        if det.get("type") == "opportunity" and saved and saved > 50:
            opportunities.append({"title": a.get("title", ""), "savings_ms": int(saved)})
    opportunities.sort(key=lambda o: o["savings_ms"], reverse=True)

    return {
        "source": "psi", "available": True,
        "performance": score("performance"), "seo": score("seo"),
        "accessibility": score("accessibility"), "best_practices": score("best-practices"),
        "lcp": disp("largest-contentful-paint"), "fcp": disp("first-contentful-paint"),
        "cls": disp("cumulative-layout-shift"), "tbt": disp("total-blocking-time"),
        "opportunities": opportunities[:5],
    }


# --------------------------------------------------------------------------- #
# Chrome UX Report (field)
# --------------------------------------------------------------------------- #
def _rating(metric: str, value):
    if value is None:
        return "unknown"
    th = {"lcp": (2500, 4000), "inp": (200, 500), "cls": (0.1, 0.25), "fcp": (1800, 3000)}
    good, ni = th.get(metric, (0, 0))
    return "good" if value <= good else ("needs_improvement" if value <= ni else "poor")


def fetch_crux(url: str) -> dict:
    if not _key():
        return {"source": "crux", "available": False, "reason": "no GOOGLE_API_KEY"}
    try:
        r = requests.post(f"{CRUX_URL}?key={_key()}", json={"url": url}, timeout=TIMEOUT)
        if r.status_code == 404:   # not enough field data for this URL
            return {"source": "crux", "available": False, "reason": "no field data for URL"}
        r.raise_for_status()
        return normalize_crux(r.json())
    except Exception as e:
        return {"source": "crux", "available": False, "reason": f"{type(e).__name__}: {e}"}


def normalize_crux(data: dict) -> dict:
    metrics = data.get("record", {}).get("metrics", {})

    def p75(key, cast=float):
        m = metrics.get(key, {})
        v = m.get("percentiles", {}).get("p75")
        try:
            return cast(v)
        except Exception:
            return None

    lcp = p75("largest_contentful_paint", int)
    inp = p75("interaction_to_next_paint", int)
    cls = p75("cumulative_layout_shift", float)
    if lcp is None and inp is None and cls is None:
        return {"source": "crux", "available": False, "reason": "no CWV metrics"}
    return {
        "source": "crux", "available": True,
        "lcp_p75": lcp, "lcp_rating": _rating("lcp", lcp),
        "inp_p75": inp, "inp_rating": _rating("inp", inp),
        "cls_p75": cls, "cls_rating": _rating("cls", cls),
    }
