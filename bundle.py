"""
bundle.py — assembles the spec's source-tagged signal bundle.

The bundle is the single shared contract between the deterministic layer and the
Claude reasoning layer (and between this app and the larger audit app). This app
builds the crawl/psi/crux parts itself; competitive/paid facts (backlinks,
keyword_gaps, link_gaps, on-page depth, GSC rankings) are merged in from an
external bundle produced by the other repo's providers.
"""

from datetime import datetime, timezone
from urllib.parse import urlparse


def crawl_block(sig: dict) -> dict:
    return {
        "source": "crawl",
        "title": sig.get("title", ""),
        "title_length": sig.get("title_len", 0),
        "no_h1_tag": sig.get("h1_count", 0) == 0,
        "multiple_h1": sig.get("h1_count", 0) > 1,
        "word_count": sig.get("word_count", 0),
        "internal_links": sig.get("internal_links", 0),
        "external_links": sig.get("external_links", 0),
        "images_missing_alt": sig.get("img_missing_alt", 0),
        "has_structured_data": bool(sig.get("schema_types")),
        "schema_types": sig.get("schema_types", []),
        "meta_description_present": bool(sig.get("meta_description")),
        "meta_description_length": sig.get("meta_description_len", 0),
        "canonical_present": bool(sig.get("canonical")),
        "viewport_present": bool(sig.get("viewport")),
        "lang_present": bool(sig.get("lang")),
        "noindex": "noindex" in (sig.get("robots") or "").lower(),
    }


def build_bundle(url: str, sig: dict, psi: dict = None, crux: dict = None,
                 external: dict = None) -> dict:
    """Return the spec-shaped bundle for a single page (+ merged competitive facts)."""
    page = {
        "url": url,
        "crawl": crawl_block(sig),
        "body_text": sig.get("body_text", ""),
    }
    if psi and psi.get("available"):
        page["psi"] = psi
    if crux and crux.get("available"):
        page["crux"] = crux

    bundle = {
        "site": urlparse(url).netloc,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "pages": [page],
        "backlinks": {},
        "keyword_gaps": [],
        "link_gaps": [],
        "competitors": [],
        "serp": [],
    }

    if external:
        # competitive / paid facts from the other repo's deterministic layer
        bundle["backlinks"] = external.get("backlinks", {}) or {}
        bundle["keyword_gaps"] = external.get("keyword_gaps", []) or []
        bundle["link_gaps"] = external.get("link_gaps", []) or []
        bundle["competitors"] = external.get("competitors", []) or []
        bundle["serp"] = external.get("serp", []) or []
        # page-level depth (on-page / rankings) if the external bundle covers this URL
        for ep in external.get("pages", []) or []:
            if ep.get("url", "").rstrip("/") == url.rstrip("/"):
                for k in ("onpage", "rankings"):
                    if ep.get(k):
                        page[k] = ep[k]
    return bundle
