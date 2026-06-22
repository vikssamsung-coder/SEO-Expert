# Bigul Organic Growth Path — Rank → Traffic → Leads

A challenger-broker playbook. The logic runs in one direction: you can't get
organic **leads** without organic **traffic**, and you can't get traffic without
**rankings**, and you can't rank without the right **pages targeting the right
keywords with enough authority and a clean technical base**. Work the layers
bottom-up; skip a layer and the ones above it leak.

```
LEADS        ← conversion: offers, CTAs, lead capture on ranking pages
  ↑
TRAFFIC      ← CTR: titles, meta, SERP features, brand familiarity
  ↑
RANKINGS     ← content depth + intent match + internal links + authority
  ↑
PAGES        ← right URL for each keyword cluster, no cannibalization
  ↑
FOUNDATION   ← crawlable, fast, indexable, E-E-A-T, schema
```

---

## Layer 0 — Foundation (fix before anything else)

If the base is broken, every other effort is taxed. This is the cheapest, highest-ROI work.

- **Crawl & index health:** valid robots.txt, clean XML sitemap, no important pages blocked or `noindex` by accident, canonical tags correct, no redirect chains. Check Search Console Coverage for excluded/error pages.
- **Speed & Core Web Vitals:** LCP, INP, CLS in the "good" band on mobile. Use the app's PageSpeed/CrUX panel; LCP under 2.5s, INP under 200ms, CLS under 0.1.
- **Mobile-first:** the page Google ranks is the mobile render. Test on mobile, not desktop.
- **E-E-A-T (critical — this is YMYL/finance):** SEBI-RA author attribution on every analysis page, named authors with bios, accurate and dated numbers, no return/profit promises, clear disclaimers. Google holds finance pages to a higher trust bar.
- **Structured data:** Article, BreadcrumbList, FAQPage, and Organization schema. FAQ schema especially earns SERP real estate.

**Tooling:** the audit app's technical_audit + PageSpeed/CrUX panel + DataForSEO on-page depth covers most of this per page.

---

## Layer 1 — Keyword & cluster strategy (where to play)

As a challenger you do **not** fight head terms ("demat account", "open trading account") against Zerodha/Groww — you lose on authority. You win on **specific, long-tail, intent-rich clusters** the big players serve generically.

**Step 1 — Map the landscape (domain-level).**
In the app: Keyword scope = *Domain-level*, run ranked keywords for Zerodha, Groww, Angel One, Upstox, 5paisa. This is your universe of terms.

**Step 2 — Find true gaps.**
Switch Gap method to *True gap (they rank, we don't)*. This returns keywords a competitor ranks for where Bigul is absent — your highest-opportunity list.

**Step 3 — Cluster by topic and tag by intent.**
Group keywords into themes and tag each by funnel stage:

| Cluster | Funnel stage | Lead intent |
|---|---|---|
| Account opening / charges / comparison | Bottom (BOFU) | Highest — ready to sign up |
| Calculators & tools (margin, brokerage, SIP, P&L) | Middle (MOFU) | High — capture via tool gating |
| F&O / algo / quant strategy | Middle–Bottom | High — Bigul's differentiator |
| Specific stock / sector analysis | Middle (MOFU) | Medium |
| Learn / education / "what is" | Top (TOFU) | Low — nurture |
| Market news / daily updates | Top (TOFU) | Low — recency traffic |

**Step 4 — Prioritize.** Score each cluster: `volume × business value × winnability`. Winnability = low-to-medium difficulty + fits the challenger thesis. Start where all three are high — usually tools, F&O/algo, and comparison terms.

---

## Layer 2 — Pages (one intent per URL)

- **Map each target keyword to exactly one URL.** One primary intent per page so two pages don't cannibalize each other for the same term.
- **Decide create vs optimize per target** using page-level SERP analysis (next layer).
- **Build hub-and-spoke clusters:** a pillar page (e.g. "Algo Trading in India") linking to spokes ("backtesting strategies", "F&O margin", "API for trading"). This concentrates topical authority.
- **Cover the money pages deliberately:** calculators, comparison pages, and account-opening pages are where traffic converts — these get the most internal links and the sharpest optimization.

---

## Layer 3 — Rank the page (win the specific SERP)

For each target keyword:

1. **Run SERP** in the app for the keyword (location India, language English). See who ranks 1–10, their page type, titles, and descriptions.
2. **Reverse-engineer the winners:** switch to *Page-level* keyword scope and point ranked keywords at the top competitor's specific URL — that shows the sub-terms and angles their winning page covers.
3. **Build something better:** match the dominant intent, cover the shared sub-topics, then add what they lack — a live calculator, fresher data, a clearer comparison table, SEBI-RA-attributed analysis, an FAQ block with FAQPage schema.
4. **Internal links:** point 3–5 relevant existing pages at the new page using descriptive anchor text. This is the most under-used ranking lever you fully control.
5. **Depth over length:** answer the query completely, not just at word count. Add the "People Also Ask" questions from the SERP as H2s.

---

## Layer 4 — Authority (backlinks & brand)

Rankings on competitive terms need off-page trust. (Backlinks needs the separate DataForSEO subscription; until then, work it manually.)

- **Digital PR / data studies:** Bigul has proprietary trading data — publish original research (retail F&O behaviour, algo adoption stats) that finance journalists cite. This is the strongest challenger link play.
- **Tool-driven links:** free calculators get linked naturally.
- **HARO / expert quotes:** get SEBI-RA analysts quoted in money media.
- **Listings & comparisons:** ensure Bigul is on every "best broker / best algo platform" listicle.
- **Internal authority routing:** funnel link equity from your highest-authority pages to the money pages.

---

## Layer 5 — Traffic (turn rankings into clicks)

A #3 ranking with a weak title underperforms a #5 with a sharp one.

- **Titles ≤60 chars, metas ≤155**, with the keyword and a reason to click (specific number, "calculator", "compare", year).
- **Win SERP features:** FAQ schema → PAA real estate; concise definitions → featured snippets; tables → comparison snippets.
- **Brand familiarity compounds CTR** — the more people see Bigul, the more they click it in results. Pair SEO with the rest of the funnel.
- **Track CTR in Search Console** per query; rewrite titles on high-impression / low-CTR pages.

---

## Layer 6 — Organic leads (the actual goal)

Traffic without conversion is vanity. Every ranking page must have a job.

- **Match the CTA to funnel stage.** BOFU pages (charges, comparison) → "Open account" / "Start free". MOFU tools → gate or soft-gate (use the calculator, then "Get this as a report" / "Open account to trade this"). TOFU learn pages → newsletter / WhatsApp / free course, then nurture.
- **Lead magnets on high-traffic TOFU pages:** strategy PDFs, model portfolios, webinar signups — capture the visitor you can't convert today.
- **Calculators are lead engines:** margin/brokerage/SIP calculators attract huge long-tail volume and convert because the user is already in a trading mindset. Add a contextual account-opening CTA on each.
- **On-page trust:** SEBI registration, real testimonials, security badges near the CTA lift conversion on YMYL pages.
- **Measure the full path:** Search Console (impressions → clicks) + analytics (clicks → signups). Optimize the weakest link, not just rankings.

---

## The operating rhythm

| Cadence | Action |
|---|---|
| **Weekly** | Publish/optimize 2–4 pages from the priority cluster list. Refresh time-sensitive market pages. |
| **Bi-weekly** | Re-run SERP on active targets; rewrite low-CTR titles; add internal links to new pages. |
| **Monthly** | Re-pull rankings (ranked keywords) to measure movement; re-score the gap list; one digital-PR / link asset. |
| **Quarterly** | Full domain-level gap analysis vs all competitors; re-prioritize clusters; technical/CWV audit sweep. |

---

## First 90 days (concrete)

- **Days 1–15:** Fix Layer 0 across the top 20 existing pages (speed, schema, E-E-A-T, indexation). Run domain-level true-gap analysis vs all 5 competitors; build the master cluster + priority sheet.
- **Days 16–45:** Ship the highest-winnability cluster — usually calculators/tools and 2–3 F&O/algo pages — each with SERP-informed content, FAQ schema, internal links, and a stage-matched CTA.
- **Days 46–75:** Build the comparison/charges BOFU cluster (highest lead intent). Launch one data-study link asset. Start title/CTR optimization on pages already ranking 5–15.
- **Days 76–90:** Re-pull rankings, measure movement, double down on what moved, cut what didn't. Set the steady weekly rhythm.

**Golden rule for Bigul:** don't try to beat Zerodha at being Zerodha. Win the specific, data-rich, algo/F&O/tool queries with genuinely better pages — and make sure every one of those pages has a clear path to opening an account.
