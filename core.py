"""
core.py — Streamlit-free SEO evaluation engine.

Two layers:
  1) Deterministic: fetch raw HTML, extract hard SEO signals, run rule-based
     technical checks (no AI, always reliable, free).
  2) AI: send signals + body text to the Claude API driven by the master
     system prompt; get back a structured JSON audit.

Keep this file import-safe so it can be reused in a pipeline without Streamlit.
Requires env var ANTHROPIC_API_KEY.
"""

import os
import re
import json
from urllib.parse import urlparse, urljoin

import requests
from bs4 import BeautifulSoup

DEFAULT_MODEL = "claude-sonnet-4-6"      # swap to "claude-opus-4-8" for deeper audits
LAST_USAGE = {"input_tokens": 0, "output_tokens": 0, "model": DEFAULT_MODEL}  # set by run_seo_eval
REQUEST_TIMEOUT = 20
MAX_TOKENS = 16000                       # raised so detailed audits don't truncate
# A browser-like UA + headers reduces 403s from WAFs (e.g. Cloudflare). If a
# site still blocks (some bot-protected pages will), fetch the HTML in a real
# browser / headless Playwright and pass it to extract_signals() directly.
USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36")
BROWSER_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}
PROMPT_PATH = os.path.join(os.path.dirname(__file__), "seo_expert_system_prompt.md")
BODY_TEXT_CAP = 12000  # chars of body text sent to the model


# --------------------------------------------------------------------------- #
# 1. FETCH + SIGNAL EXTRACTION (deterministic)
# --------------------------------------------------------------------------- #
def load_system_prompt(path: str = PROMPT_PATH) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def fetch_page(url: str):
    resp = requests.get(url, headers=BROWSER_HEADERS, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    return resp, soup


def soup_from_html(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _meta(soup, name=None, prop=None) -> str:
    if name:
        tag = soup.find("meta", attrs={"name": name})
    else:
        tag = soup.find("meta", attrs={"property": prop})
    return tag.get("content", "").strip() if tag and tag.get("content") else ""


def extract_signals(url: str, soup: BeautifulSoup) -> dict:
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    meta_desc = _meta(soup, name="description")
    robots = _meta(soup, name="robots")
    viewport = _meta(soup, name="viewport")

    canonical_tag = soup.find("link", attrs={"rel": "canonical"})
    canonical = canonical_tag.get("href", "").strip() if canonical_tag else ""

    og = {p: _meta(soup, prop=f"og:{p}") for p in ["title", "description", "image", "type", "url"]}
    tw = {p: _meta(soup, name=f"twitter:{p}") for p in ["title", "description", "image", "card"]}

    html_tag = soup.find("html")
    lang = html_tag.get("lang", "") if html_tag else ""

    h1 = [h.get_text(strip=True) for h in soup.find_all("h1")]
    h2 = [h.get_text(strip=True) for h in soup.find_all("h2")]
    h3 = [h.get_text(strip=True) for h in soup.find_all("h3")]

    # JSON-LD schema types (parse before we strip scripts)
    schema_types = []
    for s in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(s.string or "{}")
            blocks = data if isinstance(data, list) else [data]
            for b in blocks:
                if isinstance(b, dict) and b.get("@graph"):
                    blocks.extend(b["@graph"])
                t = b.get("@type") if isinstance(b, dict) else None
                if t:
                    schema_types.append(t if isinstance(t, str) else ", ".join(t))
        except Exception:
            schema_types.append("UNPARSEABLE_JSONLD")

    # images
    imgs = soup.find_all("img")
    img_total = len(imgs)
    img_missing_alt = sum(1 for i in imgs if not i.get("alt", "").strip())

    # links (internal vs external)
    domain = urlparse(url).netloc
    internal = external = 0
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("#") or href.lower().startswith("javascript"):
            continue
        netloc = urlparse(urljoin(url, href)).netloc
        if netloc in ("", domain):
            internal += 1
        else:
            external += 1

    # body text + word count (strip non-content nodes first)
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    main = soup.find("article") or soup.find("main") or soup.body or soup
    text = re.sub(r"\s+", " ", main.get_text(" ", strip=True))
    word_count = len(text.split())

    return {
        "url": url,
        "title": title,
        "title_len": len(title),
        "meta_description": meta_desc,
        "meta_description_len": len(meta_desc),
        "robots": robots,
        "canonical": canonical,
        "viewport": viewport,
        "lang": lang,
        "h1": h1,
        "h2": h2,
        "h3": h3,
        "h1_count": len(h1),
        "word_count": word_count,
        "img_total": img_total,
        "img_missing_alt": img_missing_alt,
        "internal_links": internal,
        "external_links": external,
        "schema_types": sorted(set(schema_types)),
        "og": og,
        "twitter": tw,
        "body_text": text[:BODY_TEXT_CAP],
    }


# --------------------------------------------------------------------------- #
# 2. DETERMINISTIC TECHNICAL AUDIT (no AI)
# --------------------------------------------------------------------------- #
def technical_audit(sig: dict) -> list:
    issues = []

    def add(sev, area, finding, fix):
        issues.append({"severity": sev, "area": area, "finding": finding, "fix": fix})

    t = sig["title"]
    if not t:
        add("P0", "Title", "Missing <title> tag", "Add a unique 50-60 char title with the primary keyword near the front.")
    elif sig["title_len"] > 65:
        add("P1", "Title", f"Title is {sig['title_len']} chars (>65, may truncate in SERP)", "Trim to ~55-60 chars.")
    elif sig["title_len"] < 30:
        add("P2", "Title", f"Title is short ({sig['title_len']} chars)", "Enrich with keyword + qualifier.")

    if not sig["meta_description"]:
        add("P0", "Meta", "Missing meta description", "Write a 140-160 char description with the primary keyword and a CTA.")
    elif sig["meta_description_len"] > 165:
        add("P2", "Meta", f"Meta description long ({sig['meta_description_len']} chars)", "Trim to <160 chars.")

    if sig["h1_count"] == 0:
        add("P0", "Headings", "No H1 on the page", "Add a single descriptive H1.")
    elif sig["h1_count"] > 1:
        add("P1", "Headings", f"{sig['h1_count']} H1 tags found", "Keep exactly one H1; demote the rest to H2.")

    if "noindex" in (sig["robots"] or "").lower():
        add("P0", "Indexing", "Page is set to noindex", "Remove noindex if this page should rank.")

    if not sig["canonical"]:
        add("P1", "Canonical", "No canonical tag", "Add a self-referencing canonical link.")

    if not sig["lang"]:
        add("P2", "Accessibility", "No lang attribute on <html>", 'Add lang="en-IN".')

    if not sig["viewport"]:
        add("P1", "Mobile", "No viewport meta tag", "Add a responsive viewport meta tag.")

    if sig["word_count"] < 600:
        add("P1", "Content", f"Thin content ({sig['word_count']} words)", "Expand depth to match or beat ranking competitors.")

    if sig["img_total"] and sig["img_missing_alt"]:
        add("P2", "Images", f"{sig['img_missing_alt']}/{sig['img_total']} images missing alt text", "Add descriptive, keyword-aware alt text.")

    if not sig["schema_types"]:
        add("P1", "Schema", "No JSON-LD structured data found", "Add Article/NewsArticle + BreadcrumbList (+ FAQPage if Q&A content).")

    if not sig["og"].get("title"):
        add("P2", "Social", "Missing Open Graph tags", "Add og:title/description/image and Twitter card tags.")

    if not issues:
        add("OK", "Technical", "No deterministic technical issues detected", "Focus on content depth and SERP gaps.")
    return issues


# --------------------------------------------------------------------------- #
# 3. AI EVALUATION (Claude API, driven by master system prompt)
# --------------------------------------------------------------------------- #
def _build_user_message(bundle: dict, brand_context: str = "") -> str:
    """Serialize the spec's signal bundle for Claude. Numbers come only from here."""
    import copy
    b = copy.deepcopy(bundle)
    body = ""
    pages = b.get("pages", [])
    if pages:
        body = pages[0].pop("body_text", "")  # send separately, keep bundle compact
    parts = [
        "Audit the page using ONLY the facts in BUNDLE (source-tagged). Use BODY_TEXT "
        "for content judgement. Never invent a metric that is not in BUNDLE.",
    ]
    if brand_context:
        parts.append(f"\nBRAND_CONTEXT:\n{brand_context}")
    parts.append("\nBUNDLE (JSON):\n" + json.dumps(b, ensure_ascii=False, indent=2))
    parts.append("\nBODY_TEXT (truncated):\n" + body)
    parts.append("\nReturn ONLY the JSON object defined in your output contract. No prose, no markdown fences.")
    return "\n".join(parts)


def _slice_object(text: str) -> str:
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    start = t.find("{")
    if start == -1:
        raise ValueError("no JSON object found in model output")
    return t[start:]


def _repair_truncated(s: str) -> str:
    """Close a JSON object that was cut off mid-stream so it can still parse."""
    stack = []
    in_str = esc = False
    for c in s:
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c in "{[":
                stack.append("}" if c == "{" else "]")
            elif c in "}]":
                if stack:
                    stack.pop()
    rep = s
    if in_str:                      # close an open string
        rep += '"'
    rep = re.sub(r',\s*"[^"]*"\s*:\s*$', '', rep)   # drop dangling "key":
    rep = re.sub(r',\s*"[^"]*$', '', rep)           # drop partial "key
    rep = re.sub(r',\s*$', '', rep)                 # drop trailing comma
    rep += "".join(reversed(stack))                 # close open [ and {
    return rep


def _extract_json(text: str) -> dict:
    """Pull the first complete JSON object from model text; repair if truncated.

    Handles markdown fences, leading/trailing prose, and brace-matches so a
    stray { or } inside a string doesn't break boundary detection.
    """
    body = _slice_object(text)
    depth = 0
    in_str = esc = False
    for i, c in enumerate(body):
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(body[:i + 1])
    # never closed -> truncated; repair and parse
    return json.loads(_repair_truncated(body))


def run_seo_eval(bundle: dict, model: str = DEFAULT_MODEL, use_web_search: bool = False,
                 brand_context: str = "", max_tokens: int = MAX_TOKENS):
    """Returns (parsed_dict_or_None, raw_text). `bundle` is the spec signal bundle.

    Strategy:
      1. Call the model (with web search if requested; fall back if the tool
         version is unavailable).
      2. Parse. If parsing fails, retry once with an assistant prefill of "{"
         which forces the model to emit pure JSON with no preamble.
    """
    from anthropic import Anthropic  # imported lazily so the file stays import-safe

    client = Anthropic()  # reads ANTHROPIC_API_KEY from env
    system_prompt = load_system_prompt()
    user_msg = _build_user_message(bundle, brand_context)

    global LAST_USAGE
    LAST_USAGE = {"input_tokens": 0, "output_tokens": 0, "model": model}

    def _acc(resp):
        u = getattr(resp, "usage", None)
        if u:
            LAST_USAGE["input_tokens"] += getattr(u, "input_tokens", 0) or 0
            LAST_USAGE["output_tokens"] += getattr(u, "output_tokens", 0) or 0

    def _call(with_search: bool, prefill: bool = False):
        messages = [{"role": "user", "content": user_msg}]
        if prefill:
            messages.append({"role": "assistant", "content": "{"})
        kwargs = dict(
            model=model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=messages,
        )
        if with_search:
            # NOTE: confirm the current web search tool version string at
            # https://docs.claude.com — update if this errors.
            kwargs["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}]
        return client.messages.create(**kwargs)

    def _text(resp):
        return "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")

    # --- first attempt ---
    try:
        resp = _call(use_web_search)
    except Exception:
        resp = _call(False)  # web search tool/version unavailable -> single page
    _acc(resp)
    raw = _text(resp)
    try:
        return _extract_json(raw), raw
    except Exception:
        pass

    # --- retry: force pure JSON via assistant prefill (no tools so prefill is allowed) ---
    try:
        resp2 = _call(False, prefill=True)
        _acc(resp2)
        raw2 = "{" + _text(resp2)
        return _extract_json(raw2), raw2
    except Exception:
        return None, raw


def evaluate_url(url: str, model: str = DEFAULT_MODEL, use_web_search: bool = False,
                 brand_context: str = "") -> dict:
    """End-to-end convenience wrapper for pipeline use (crawl-only bundle)."""
    import bundle as bundle_mod
    _, soup = fetch_page(url)
    sig = extract_signals(url, soup)
    tech = technical_audit(sig)
    bdl = bundle_mod.build_bundle(url, sig)
    ai, raw = run_seo_eval(bdl, model=model, use_web_search=use_web_search, brand_context=brand_context)
    return {"signals": sig, "bundle": bdl, "technical_audit": tech, "ai_audit": ai, "ai_raw": raw}
