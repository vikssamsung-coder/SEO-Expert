# Deploying the Bigul SEO Evaluator to Streamlit Community Cloud

## Files this repo must contain
app.py · core.py · render.py · providers.py · bundle.py · seo_expert_system_prompt.md
requirements.txt · packages.txt

`packages.txt` installs the Linux libraries Chromium needs. The Chromium binary
itself is installed at runtime by `render.install_browser()` (cached).

## Secrets (Settings → Secrets, TOML)
    ANTHROPIC_API_KEY   = "sk-ant-..."     # required (reasoning)
    GOOGLE_API_KEY      = "AIzaSy..."       # optional: enables PageSpeed + CrUX
    DATAFORSEO_LOGIN    = "you@email.com"   # optional: only if this app calls DataForSEO
    DATAFORSEO_PASSWORD = "..."             # optional

- ANTHROPIC_API_KEY is the only hard requirement.
- GOOGLE_API_KEY (one key, with **PageSpeed Insights API** and **Chrome UX Report
  API** both enabled) unlocks the free Performance + Core Web Vitals signals.
- The app reads keys from Streamlit Secrets on cloud, or env vars locally.

## Steps
1. Push the files above to a GitHub repo.
2. share.streamlit.io → New app → pick the repo and `app.py`.
3. Add the secrets above.
4. Deploy. First boot is slower (downloads Chromium); later loads are fast.

## Competitive data — two ways
This app reasons over the spec's **signal bundle**. It builds the crawl + psi +
crux parts itself. Competitive/paid facts can arrive two ways, and both merge
into the same bundle (Claude returns a `competitive_moves` block either way):

1. **Live DataForSEO** — tick "Use DataForSEO live (paid)" in the sidebar (needs
   DATAFORSEO_LOGIN/PASSWORD). Fetches backlinks + authority gap, keyword gaps,
   competitor discovery + SERP, and on-page depth. NOTE: each run makes several
   PAID calls, so the toggle is OFF by default. Keyword gaps = the top
   competitor's ranked keywords (confirm our_rank in GSC); on-page = the current
   URL only (a full-site crawl is async and not in this synchronous flow).
2. **Uploaded bundle JSON** — export the bundle from the larger audit app's
   deterministic layer and upload it via "Competitive bundle JSON". Use this to
   avoid live API spend or to bring GSC/link-gap data this app does not fetch.

## Run locally
    pip install -r requirements.txt
    python -m playwright install chromium
    export ANTHROPIC_API_KEY=sk-ant-...
    export GOOGLE_API_KEY=AIza...        # optional
    streamlit run app.py
