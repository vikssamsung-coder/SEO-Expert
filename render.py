"""
render.py — headless-Chromium helpers (Playwright) for the SEO Evaluator.

Designed to run on Streamlit Community Cloud:
  * system libs come from packages.txt
  * the Chromium binary is installed at runtime via install_browser()
  * all Playwright calls run inside a worker thread so they don't collide with
    Streamlit's asyncio loop (the classic "Sync API inside asyncio loop" error)

Every public function degrades gracefully: if Playwright/Chromium is missing or
the page blocks us, callers should treat a raised exception / None as "no
screenshot" and keep showing the card-based audit.
"""

import sys
import subprocess
from concurrent.futures import ThreadPoolExecutor

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36")
VIEWPORT_W = 1366
NAV_TIMEOUT = 45000


def _in_thread(fn, *args, **kwargs):
    """Run blocking Playwright sync code in a fresh thread (no event loop)."""
    with ThreadPoolExecutor(max_workers=1) as ex:
        return ex.submit(fn, *args, **kwargs).result()


def install_browser() -> bool:
    """Idempotent: download the Chromium binary. Fast no-op once present."""
    try:
        subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            check=True, capture_output=True, timeout=600,
        )
        return True
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# rendered HTML (fallback when requests is blocked, e.g. WAF on datacenter IPs)
# --------------------------------------------------------------------------- #
def _html_impl(url: str) -> str:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": VIEWPORT_W, "height": 900},
                                  device_scale_factor=1, user_agent=UA)
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=NAV_TIMEOUT)
        page.wait_for_timeout(1200)
        html = page.content()
        browser.close()
        return html


def fetch_html_rendered(url: str) -> str:
    return _in_thread(_html_impl, url)


# --------------------------------------------------------------------------- #
# full-page screenshot + element boxes
# --------------------------------------------------------------------------- #
_RECT_JS = ("e => { const r = e.getBoundingClientRect();"
            " return {x: r.x + window.scrollX, y: r.y + window.scrollY,"
            " w: r.width, h: r.height}; }")


def _locate(page, target: dict):
    """Return absolute-document box {x,y,w,h} for a target, or None."""
    def _try(locator):
        try:
            if locator.count() == 0:
                return None
            locator.scroll_into_view_if_needed(timeout=2500)
            r = locator.evaluate(_RECT_JS)
            if r and r["w"] > 1 and r["h"] > 1:
                return r
        except Exception:
            return None
        return None

    box = None
    if target.get("css_selector"):
        box = _try(page.locator(target["css_selector"]).first)
    if not box and target.get("anchor_text"):
        box = _try(page.get_by_text(target["anchor_text"], exact=False).first)
    return box


def _shot_impl(url: str, targets: list):
    from playwright.sync_api import sync_playwright
    out = {"png": None, "html": "", "boxes": {}}
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": VIEWPORT_W, "height": 900},
                                  device_scale_factor=1, user_agent=UA)
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=NAV_TIMEOUT)
        page.wait_for_timeout(1500)
        out["html"] = page.content()
        try:
            out["png"] = page.screenshot(full_page=True)
        except Exception:
            out["png"] = page.screenshot(full_page=False)  # very tall pages
        for t in targets:
            b = _locate(page, t)
            if b:
                out["boxes"][t["id"]] = b
        browser.close()
    return out


def screenshot_and_locate(url: str, targets: list) -> dict:
    """Returns {'png': bytes|None, 'html': str, 'boxes': {id: {x,y,w,h}}}.

    `targets` is a list of {'id': int, 'anchor_text': str, 'css_selector': str}.
    """
    return _in_thread(_shot_impl, url, targets)
