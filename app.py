"""
app.py — Bigul Growth Studio.

A marketer-grade workspace, organised into tabs:
  📊 Dashboard      — KPIs + recent activity at a glance
  🔍 Analyze        — run (or re-open) a page audit; issues boxed on the page
  🗂 Saved analyses — re-open any past audit WITHOUT re-spending
  ✅ Tasks          — every page's tasks, prioritised, trackable, exportable
  💰 Spend          — page-wise & date-wise API spend with history

Local stores (JSON, beside this file): analysis_store / task_store / cost_store.
"""

import io
import os
import json
from datetime import datetime

import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import streamlit as st

import core
try:
    import render
    HAS_RENDER = True
except Exception:                 # Playwright absent -> screenshots simply disabled
    render = None
    HAS_RENDER = False
import providers
import dataforseo
import tasks as tasklib
import costs
import analyses
import kvstore
import auth
import bundle as bundle_mod

st.set_page_config(page_title="Bigul Growth Studio", page_icon="🚀", layout="wide")

user = auth.require_login()   # blocks here until a valid user signs in

# secrets -> env
try:
    for _k in ("ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "DATAFORSEO_LOGIN",
               "DATAFORSEO_PASSWORD", "DATAFORSEO_B64"):
        if _k in st.secrets:
            os.environ[_k] = str(st.secrets[_k])
except Exception:
    pass


@st.cache_resource(show_spinner="Setting up the browser (first run only)…")
def _setup_browser():
    if not HAS_RENDER:
        return False
    try:
        return bool(render.install_browser())
    except Exception:
        return False


browser_ready = _setup_browser()

# --------------------------------------------------------------------------- #
SEV_EMOJI = {"P0": "🔴", "P1": "🟡", "P2": "🔵", "OK": "🟢"}
SEV_COLOR = {"P0": "#F15B4D", "P1": "#FFC400", "P2": "#008490", "OK": "#00C7A3"}
SEV_TXT = {"P0": "#fff", "P1": "#231F20", "P2": "#fff", "OK": "#231F20"}
SEV_ORDER = {"P0": 0, "P1": 1, "P2": 2, "OK": 3}
BLUE, RED = (83, 103, 252), (241, 91, 77)
PANEL_H = 760

WHERE_MAP = {
    "Title": "<title> tag in <head>", "Meta": "<meta description> in <head>",
    "Headings": "H1 / H2 tags in the body", "Indexing": "<meta robots> / headers",
    "Canonical": "<link rel=canonical> in <head>", "Accessibility": "<html lang> attribute",
    "Mobile": "<meta viewport> in <head>", "Content": "Main article body",
    "Images": "<img> tags in the body", "Schema": "JSON-LD <script> in <head>",
    "Social": "Open Graph / Twitter meta in <head>", "Technical": "Whole page",
}

st.markdown("""
<style>
  .stApp { font-family:'Inter','Roboto',sans-serif; }
  h1,h2,h3,h4 { font-family:'Poppins','Inter',sans-serif; letter-spacing:-.2px; }
  /* hero */
  .hero{background:linear-gradient(110deg,#5367FC 0%,#3A4CD6 45%,#00A88E 130%);
        border-radius:18px;padding:22px 28px;margin:2px 0 14px;color:#fff;
        box-shadow:0 10px 30px rgba(83,103,252,.25);}
  .hero h1{color:#fff !important;margin:0;font-size:1.7rem;}
  .hero p{margin:4px 0 0;color:#eef1ff;font-size:.95rem;}
  .hero .pill{display:inline-block;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.25);
        padding:3px 11px;border-radius:999px;font-size:.72rem;margin-right:6px;margin-top:10px;color:#fff;}
  /* KPI cards — theme-adaptive: only a border, text inherits the theme colour */
  div[data-testid="stMetric"]{border:1px solid rgba(125,138,163,.28);border-radius:14px;
        padding:14px 16px;}
  div[data-testid="stMetricValue"]{font-family:'Poppins',sans-serif;}
  div[data-testid="stMetricLabel"]{text-transform:uppercase;font-size:.7rem;letter-spacing:.6px;opacity:.75;}
  /* tabs */
  button[data-baseweb="tab"]{font-weight:600;font-size:.98rem;}
  .stTabs [data-baseweb="tab-list"]{gap:6px;}
  /* detail card: self-contained dark spotlight (readable on light AND dark themes) */
  .detail-card{background:#0E1726;color:#E6EAF2;border:1px solid #233047;
        border-radius:12px;padding:18px 20px;margin-top:6px;}
  .detail-card h3{color:#fff;margin-top:0;}
  .where-box{background:#152033;border-left:4px solid #5367FC;padding:9px 13px;
        border-radius:6px;margin:9px 0;color:#cdd6e6;}
  .detail-card .label{color:#9aa6bd;font-size:.74rem;text-transform:uppercase;letter-spacing:.5px;margin-bottom:2px;}
  .stButton button{ text-align:left; border-radius:9px; }
  .stDownloadButton button{ border-radius:9px; }
</style>""", unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def badge(sev):
    return (f"<span style='background:{SEV_COLOR.get(sev,'#888')};color:{SEV_TXT.get(sev,'#fff')};"
            f"padding:2px 9px;border-radius:5px;font-weight:600;font-size:.8rem'>{sev}</span>")


def _font(size):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
              "C:\\Windows\\Fonts\\arialbd.ttf"]:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def normalize_ai(ai):
    out = []
    for cat in ai.get("categories", []):
        for iss in cat.get("issues", []):
            if iss.get("severity") == "OK":
                continue
            out.append({
                "source": "AI", "category": cat.get("name", ""),
                "severity": iss.get("severity", "P2"), "title": iss.get("title", ""),
                "where": iss.get("where", ""), "visible": bool(iss.get("visible")),
                "anchor_text": iss.get("anchor_text", "") or "",
                "css_selector": iss.get("css_selector", "") or "",
                "current_state": iss.get("current_state", ""),
                "why_it_matters": iss.get("why_it_matters", ""),
                "steps": iss.get("steps", []),
                "recommended_options": iss.get("recommended_options", []) or [],
                "owner": iss.get("owner", ""),
                "effort": iss.get("effort", ""), "expected_impact": iss.get("expected_impact", ""),
            })
    return out


def normalize_tech(tech):
    out, dev = [], {"Indexing", "Canonical", "Schema", "Mobile", "Accessibility", "Social"}
    for t in tech:
        if t["severity"] == "OK":
            continue
        out.append({
            "source": "Auto", "category": t["area"], "severity": t["severity"],
            "title": t["finding"], "where": WHERE_MAP.get(t["area"], t["area"]),
            "visible": False, "anchor_text": "", "css_selector": "",
            "current_state": t["finding"], "why_it_matters": "Deterministic technical check.",
            "steps": [t["fix"]], "recommended_options": [],
            "owner": "Dev" if t["area"] in dev else "Content", "effort": "S", "expected_impact": "",
        })
    return out


def draw_boxes(img, items, highlight_idx):
    im = img.copy()
    d = ImageDraw.Draw(im)
    f = _font(26)
    for idx, b, num in items:
        col = RED if idx == highlight_idx else BLUE
        x0, y0 = b["x"] - 4, b["y"] - 4
        x1, y1 = b["x"] + b["w"] + 4, b["y"] + b["h"] + 4
        d.rectangle([x0, y0, x1, y1], outline=col, width=4)
        d.rectangle([x0, y0 - 30, x0 + 30, y0], fill=col)
        d.text((x0 + 7, y0 - 29), str(num), fill="white", font=f)
    return im


def crop_around(img, box, pad=160):
    W, H = img.size
    x0 = max(0, int(box["x"] - pad)); y0 = max(0, int(box["y"] - pad))
    x1 = min(W, int(box["x"] + box["w"] + pad)); y1 = min(H, int(box["y"] + box["h"] + pad))
    return img.crop((x0, y0, x1, y1))


def merge_external(a, b):
    if not a:
        return b
    if not b:
        return a
    out = dict(a)
    for k in ("backlinks", "competitors", "serp"):
        if b.get(k):
            out[k] = b[k]
    for k in ("keyword_gaps", "link_gaps", "pages"):
        out[k] = (a.get(k) or []) + (b.get(k) or [])
    return out


def render_detail(iss):
    meta = " · ".join(x for x in [iss.get("owner"),
                                  (iss.get("effort") and iss["effort"] + " effort"),
                                  (iss.get("expected_impact") and iss["expected_impact"] + " impact"),
                                  iss.get("source")] if x)
    steps = "".join(f"<li style='margin:4px 0'>{s}</li>" for s in iss.get("steps", []))
    st.markdown(f"""
    <div class='detail-card'>
      <div>{badge(iss['severity'])} &nbsp;<span style='color:#8c97ad'>{iss.get('category','')}</span></div>
      <h3>{iss.get('title','')}</h3>
      <div style='color:#8c97ad;font-size:.82rem;margin-bottom:8px'>{meta}</div>
      <div class='label'>📍 Where</div><div class='where-box'>{iss.get('where') or '—'}</div>
      <div class='label'>Current state</div><div style='margin-bottom:10px'>{iss.get('current_state') or '—'}</div>
      <div class='label'>Why it matters</div><div style='margin-bottom:10px'>{iss.get('why_it_matters') or '—'}</div>
      <div class='label'>✅ What to do</div><ol style='margin-top:4px;padding-left:20px'>{steps or '<li>—</li>'}</ol>
    </div>""", unsafe_allow_html=True)
    opts = iss.get("recommended_options") or []
    if opts:
        st.markdown("**📝 Cues for marketers — ranked, copy-ready (hover a box → copy icon):**")
        for o in opts:
            st.caption(f"Option {o.get('rank','')} — {o.get('rationale','')}")
            st.code(o.get("option", ""), language=None)


def run_full_eval(url, model, use_web_search, brand_context, capture_shots,
                  browser_ready, fetch_speed, external):
    try:
        resp, soup = core.fetch_page(url)
    except Exception:
        if HAS_RENDER:
            soup = core.soup_from_html(render.fetch_html_rendered(url))
        else:
            raise
    sig = core.extract_signals(url, soup)
    tech = core.technical_audit(sig)

    psi = providers.fetch_psi(url) if fetch_speed else None
    crux = providers.fetch_crux(url) if fetch_speed else None
    bdl = bundle_mod.build_bundle(url, sig, psi=psi, crux=crux, external=external)

    ai, raw = core.run_seo_eval(bdl, model=model, use_web_search=use_web_search,
                                brand_context=brand_context)
    issues = (normalize_ai(ai) if ai else []) + normalize_tech(tech)
    issues.sort(key=lambda x: (SEV_ORDER.get(x["severity"], 9), x["source"] != "AI"))

    png, boxes, shot_error, n_targets = None, {}, "", 0
    if capture_shots and ai and browser_ready:
        targets = [{"id": i, "anchor_text": iss["anchor_text"], "css_selector": iss["css_selector"]}
                   for i, iss in enumerate(issues)
                   if iss["visible"] and (iss["anchor_text"] or iss["css_selector"])]
        n_targets = len(targets)
        try:
            shot = render.screenshot_and_locate(url, targets)
            png, boxes = shot["png"], shot["boxes"]
        except Exception as e:
            shot_error = f"{type(e).__name__}: {e}"

    return {"url": url, "model": model, "sig": sig, "tech": tech, "ai": ai, "raw": raw,
            "issues": issues, "png": png, "boxes": boxes, "shot_error": shot_error,
            "n_targets": n_targets, "browser_ready": browser_ready,
            "psi": psi, "crux": crux, "bundle": bdl}


# --------------------------------------------------------------------------- #
# the full results view (used by Analyze AND Saved analyses)
# --------------------------------------------------------------------------- #
def render_results(res):
    sig, ai, issues = res.get("sig") or {}, res.get("ai"), res.get("issues") or []
    if not ai:
        st.warning("Could not parse the model's JSON. Raw output below.")
        st.code(res.get("raw", "")); return
    stamp = datetime.now().strftime("%d%b%Y")
    from_store = res.get("_from_store")
    if from_store:
        st.success(f"📂 Saved analysis from {res.get('_saved_ts','')[:16]} — no API spend.")

    boxes = res.get("boxes") or {}
    full_img = Image.open(io.BytesIO(res["png"])).convert("RGB") if res.get("png") else None
    marker_items = sorted(boxes.items(), key=lambda kv: kv[1]["y"])
    marker_num = {idx: n + 1 for n, (idx, _) in enumerate(marker_items)}

    # page-level tasks (built once; reused by the board below)
    tlist = tasklib.merge_page(res["url"], tasklib.build_tasks(res["url"], issues, ai))
    t_done, t_total, t_pct = tasklib.progress(tlist)

    hist = analyses.score_history(res["url"])
    imp = analyses.improvement(res["url"])
    cur = ai.get("overall_score")
    prev_score = hist[-2]["score"] if len(hist) >= 2 else None
    score_delta = (cur - prev_score) if (cur is not None and prev_score is not None) else None

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Score", f"{cur if cur is not None else '—'}/100",
              delta=score_delta, help="Δ vs the previous evaluation of this page")
    c2.metric("Words", sig.get("word_count", "—"))
    c3.metric("Title chars", sig.get("title_len", "—"))
    c4.metric("H1", sig.get("h1_count", "—"))
    c5.metric("Boxed on page", len(boxes))
    st.info(ai.get("verdict", ""))
    counts = {s: sum(1 for i in issues if i["severity"] == s) for s in ["P0", "P1", "P2"]}
    st.markdown(f"**Primary keyword (est.):** {ai.get('primary_keyword_guess','—')}  |  "
                f"🔴 {counts['P0']} · 🟡 {counts['P1']} · 🔵 {counts['P2']}")

    # ----- score history, task completion & re-evaluate -----
    sp1, sp2 = st.columns([2, 1])
    with sp1:
        st.markdown("##### 📈 Score over evaluations")
        if len(hist) >= 2:
            sh = pd.DataFrame(hist)
            sh["#"] = range(1, len(sh) + 1)
            st.line_chart(sh.set_index("#")[["score"]])
            if imp:
                arrow = "▲" if imp["delta"] > 0 else ("▼" if imp["delta"] < 0 else "▬")
                st.caption(f"{arrow} {imp['first']} → {imp['latest']} "
                           f"({'+' if imp['delta']>0 else ''}{imp['delta']}) across {imp['evals']} evaluations.")
        else:
            st.caption("First evaluation recorded. Complete the tasks, then re-evaluate to chart the lift.")
    with sp2:
        st.markdown("##### ✅ Task completion")
        st.progress(int(t_pct), text=f"{t_done}/{t_total} done ({t_pct:.0f}%)")
        if t_total and t_done == t_total:
            st.success("All tasks done — re-evaluate to capture the improvement.")
        if st.button("🔁 Re-evaluate this page (re-runs the audit · spends)",
                     key=f"reeval_{res['url']}", use_container_width=True):
            st.session_state["reeval_url"] = res["url"]
            st.rerun()

    psi, crux = res.get("psi"), res.get("crux")
    if (psi and psi.get("available")) or (crux and crux.get("available")):
        p1, p2, p3, p4, p5 = st.columns(5)
        if psi and psi.get("available"):
            p1.metric("Performance", psi.get("performance", "—"))
            p2.metric("SEO (Lighthouse)", psi.get("seo", "—"))
        if crux and crux.get("available"):
            p3.metric("LCP p75", f"{(crux.get('lcp_p75') or 0)/1000:.1f}s", crux.get("lcp_rating", ""))
            p4.metric("INP p75", f"{crux.get('inp_p75','—')} ms", crux.get("inp_rating", ""))
            p5.metric("CLS p75", crux.get("cls_p75", "—"), crux.get("cls_rating", ""))

    with st.expander("🔎 Signals collected — which source detected what", expanded=False):
        rows_src = [("On-page crawl (free)", "✅",
                     f"title, {sig.get('h1_count','?')} H1, {sig.get('word_count','?')} words, "
                     f"{len(sig.get('schema_types',[]))} schema types, {sig.get('internal_links','?')} internal links")]
        _psi = res.get("psi")
        rows_src.append(("PageSpeed / Lighthouse (free)", "✅" if (_psi and _psi.get("available")) else "⛔",
                         (f"Performance {_psi.get('performance')}, SEO {_psi.get('seo')}"
                          if (_psi and _psi.get("available")) else (_psi or {}).get("reason", "turned off"))))
        _crux = res.get("crux")
        rows_src.append(("Core Web Vitals — CrUX (free)", "✅" if (_crux and _crux.get("available")) else "⛔",
                         (f"LCP {_crux.get('lcp_rating')}, INP {_crux.get('inp_rating')}, CLS {_crux.get('cls_rating')}"
                          if (_crux and _crux.get("available")) else (_crux or {}).get("reason", "turned off"))))
        _b = res.get("bundle", {}) or {}
        _bl, _kg, _cp = _b.get("backlinks") or {}, _b.get("keyword_gaps") or [], _b.get("competitors") or []
        rows_src.append(("DataForSEO (paid)", "✅" if (_bl or _kg or _cp) else "⛔",
                         (f"backlinks {'yes' if _bl else 'no'}, keyword gaps {len(_kg)}, competitors {len(_cp)}"
                          if (_bl or _kg or _cp) else "off — enable live toggle or upload a bundle")))
        st.dataframe(pd.DataFrame(rows_src, columns=["Source", "Got data?", "What it returned"]),
                     use_container_width=True, hide_index=True)

    if browser_ready and not from_store and res.get("shot_error"):
        st.caption(f"Screenshot skipped: {res['shot_error']} · the audit still works below.")

    st.divider()
    left, right = st.columns([2, 3], gap="large")
    with left:
        st.markdown("#### Issues — scroll & click")
        list_box = st.container(height=PANEL_H)
        with list_box:
            for i, iss in enumerate(issues):
                pin = f" 📍{marker_num[i]}" if i in marker_num else ""
                if st.button(f"{SEV_EMOJI.get(iss['severity'],'⚪')}  {iss['title']}{pin}",
                             key=f"iss_{res['url']}_{i}", use_container_width=True):
                    st.session_state[f"sel_{res['url']}"] = i
    with right:
        detail_box = st.container(height=PANEL_H)
        with detail_box:
            sel = min(st.session_state.get(f"sel_{res['url']}", 0), len(issues) - 1)
            iss = issues[sel]
            render_detail(iss)
            # 2) the page snapshot — distinct per issue, not the same full image everywhere
            if full_img is not None and sel in boxes:
                st.markdown("---")
                items = [(idx, boxes[idx], marker_num[idx]) for idx in boxes]
                annotated = draw_boxes(full_img, items, highlight_idx=sel)
                st.markdown(f"**📸 On the page — marker {marker_num[sel]} (zoomed):**")
                st.image(crop_around(annotated, boxes[sel], pad=170), use_container_width=True)
                with st.expander("See full page"):
                    st.image(annotated, use_container_width=True)
            elif full_img is not None and not iss["visible"]:
                st.markdown("---")
                st.caption("This fix lives in the page code / <head> — nothing to highlight visually. "
                           "The exact current value is shown above under *Current state*.")

    g1, g2 = st.columns(2)
    with g1:
        if ai.get("content_gaps"):
            st.markdown("#### Content gaps")
            for x in ai["content_gaps"]:
                st.markdown(f"- {x}")
    with g2:
        if ai.get("quick_wins"):
            st.markdown("#### Quick wins")
            for x in ai["quick_wins"]:
                st.markdown(f"- {x}")
    cm = ai.get("competitive_moves") or {}
    if cm.get("keyword_gaps") or cm.get("link_gaps") or cm.get("positioning_note"):
        st.markdown("#### Competitive moves")
        if cm.get("positioning_note"):
            st.caption(cm["positioning_note"])
        if cm.get("keyword_gaps"):
            st.markdown("**Keyword gaps**")
            st.dataframe(pd.DataFrame(cm["keyword_gaps"]), use_container_width=True, hide_index=True)
        if cm.get("link_gaps"):
            st.markdown("**Link gaps**")
            st.dataframe(pd.DataFrame(cm["link_gaps"]), use_container_width=True, hide_index=True)

    # exports
    rows = [{"severity": i["severity"], "source": i["source"], "category": i["category"],
             "issue": i["title"], "where": i["where"], "current_state": i["current_state"],
             "why_it_matters": i["why_it_matters"], "steps": " | ".join(i["steps"]),
             "owner": i["owner"], "effort": i["effort"], "expected_impact": i["expected_impact"],
             "recommended_options": " || ".join(
                 f"{o.get('rank','')}. {o.get('option','')}" for o in (i.get("recommended_options") or []))}
            for i in issues]
    issues_df = pd.DataFrame(rows)
    xbuf = io.BytesIO()
    with pd.ExcelWriter(xbuf, engine="openpyxl") as xw:
        (issues_df if not issues_df.empty else pd.DataFrame([{"info": "no issues"}])).to_excel(
            xw, sheet_name="Action Plan", index=False)
        pd.DataFrame(res.get("tech") or []).to_excel(xw, sheet_name="Technical Checks", index=False)
    e1, e2 = st.columns(2)
    e1.download_button("⬇️ Excel action plan", data=xbuf.getvalue(),
                       file_name=f"SEO_Audit_{stamp}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    md = [f"# SEO Audit — {res['url']}",
          f"_score {ai.get('overall_score','—')}/100_", "", f"**Verdict:** {ai.get('verdict','')}", ""]
    for r in rows:
        md.append(f"### [{r['severity']}] {r['issue']}  ({r['owner']} · {r['effort']})")
        md.append(f"- **Where:** {r['where']}")
        md.append(f"- **Now:** {r['current_state']}")
        md.append(f"- **Steps:** {r['steps']}")
        if r.get("recommended_options"):
            md.append(f"- **Copy-ready options:** {r['recommended_options']}")
        md.append("")
    e2.download_button("⬇️ Markdown brief", data="\n".join(md).encode("utf-8"),
                       file_name=f"SEO_Audit_{stamp}.md", mime="text/markdown")

    # this page's task board — auto-saves, stays in sync with the Tasks tab
    st.markdown("#### 📋 Tasks for this page")
    edited = st.data_editor(
        tasklib.tasks_df(tlist), hide_index=True, use_container_width=True,
        key=f"ed_{res['url']}", column_order=tasklib.DISPLAY_COLS,
        disabled=[c for c in tasklib.DISPLAY_COLS if c not in ("status", "notes")],
        column_config={
            "task": st.column_config.TextColumn("task", width="large"),
            "status": st.column_config.SelectboxColumn(
                "status", options=["Todo", "In progress", "Done"], required=True),
            "notes": st.column_config.TextColumn("notes", width="medium")})
    changed = False                       # auto-save: persist the moment anything changes
    for i in range(len(tlist)):
        try:
            ns, nn = edited.iloc[i]["status"], edited.iloc[i]["notes"]
            if ns != tlist[i]["status"] or (nn or "") != (tlist[i]["notes"] or ""):
                tlist[i]["status"], tlist[i]["notes"] = ns, nn
                changed = True
        except Exception:
            pass
    if changed:
        tasklib.set_page_tasks(res["url"], tlist)
        st.rerun()
    st.caption("Changes auto-save and appear in the **Tasks** tab instantly. "
               "Re-evaluate above once everything is Done to measure the score lift.")


# --------------------------------------------------------------------------- #
# SIDEBAR — global settings
# --------------------------------------------------------------------------- #
with st.sidebar:
    auth.logout_button(st.sidebar)
    _be = kvstore.backend()
    st.caption(("🟢 Durable storage (database)" if _be == "database"
                else "🟡 Local storage — set DATABASE_URL for persistence on cloud"))
    st.header("⚙️ Settings")
    model = st.selectbox("Model", ["claude-sonnet-4-6", "claude-opus-4-8"], index=0)
    use_web_search = st.checkbox("Live competitor / SERP gap analysis", value=False)
    if browser_ready:
        capture_shots = st.checkbox("Capture page screenshots", value=True)
    else:
        capture_shots = False
    has_google = bool(os.environ.get("GOOGLE_API_KEY"))
    fetch_speed = st.checkbox("PageSpeed + Core Web Vitals (free)", value=has_google,
                              disabled=not has_google)
    if not has_google:
        st.caption("Add GOOGLE_API_KEY to enable speed & CWV.")
    ext_file = st.file_uploader("Competitive bundle JSON (optional)", type=["json"])
    has_dfs = dataforseo.have_creds()
    use_dfs = st.checkbox("Use DataForSEO live (paid)", value=False, disabled=not has_dfs)
    if not has_dfs:
        st.caption("Add DATAFORSEO creds to enable.")
    dfs_sel, dfs_comp, dfs_loc, dfs_lang, dfs_kw = set(), "zerodha.com, groww.in", "India", "English", ""
    dfs_scope, dfs_method, dfs_comp_page = "Domain-level", "Competitor's keywords", ""
    if use_dfs:
        dfs_comp = st.text_input("Competitors (comma-sep)", value=dfs_comp)
        dfs_loc = st.text_input("Location", value=dfs_loc)
        dfs_lang = st.text_input("Language", value=dfs_lang)
        dfs_kw = st.text_input("Target keyword (for SERP)", value="")
        if st.checkbox("Backlinks & authority gap", value=True): dfs_sel.add("backlinks")
        if st.checkbox("Keyword gaps vs competitors", value=True): dfs_sel.add("keywords")
        if "keywords" in dfs_sel:
            dfs_scope = st.radio("Keyword scope", ["Domain-level", "Page-level"], horizontal=True)
            dfs_method = st.radio("Gap method",
                                  ["Competitor's keywords", "True gap (they rank, we don't)"])
            if dfs_scope == "Page-level":
                dfs_comp_page = st.text_input("Competitor page URL", placeholder="https://zerodha.com/…")
        if st.checkbox("Competitor discovery + SERP", value=True): dfs_sel.add("competitors_serp")
        if st.checkbox("On-page depth (this page)", value=True): dfs_sel.add("onpage")
    brand_context = st.text_area("Brand context (fed to the model)",
        value=("Bigul is a discount-broking + algo-trading brand. Avoid head-term "
               "competition with Zerodha/Groww; favour long-tail, data-specific, "
               "algo/F&O cluster queries. Finance YMYL page."), height=110)


# --------------------------------------------------------------------------- #
# HERO + TABS
# --------------------------------------------------------------------------- #
st.markdown("""
<div class="hero">
  <h1>🚀 Bigul Growth Studio</h1>
  <p>Audit pages, turn findings into tracked tasks, and watch your API spend — in one place.</p>
  <span class="pill">Challenger SEO</span><span class="pill">Page-wise tasks</span>
  <span class="pill">Spend tracking</span><span class="pill">No re-spend on saved audits</span>
</div>""", unsafe_allow_html=True)

tab_dash, tab_analyze, tab_saved, tab_tasks, tab_spend = st.tabs(
    ["📊 Dashboard", "🔍 Analyze", "🗂 Saved analyses", "✅ Tasks", "💰 Spend"])

# ---------------- Dashboard ---------------- #
with tab_dash:
    allt = tasklib.all_tasks()
    total_tasks = len(allt)
    closed = sum(1 for t in allt if t.get("status") == "Done")
    open_tasks = total_tasks - closed
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Pages evaluated", analyses.count())
    k2.metric("Total tasks", total_tasks)
    k3.metric("Open tasks", open_tasks)
    k4.metric("Closed tasks", closed)
    if total_tasks:
        pct = closed / total_tasks * 100
        st.progress(int(pct), text=f"Task completion {pct:.0f}%  ·  {closed}/{total_tasks} done")

    st.markdown("#### Recent analyses")
    md = analyses.meta_df()
    if md.empty:
        st.info("No analyses yet — head to the **Analyze** tab and evaluate a page.")
    else:
        view = md.copy()
        view["improvement"] = view["url"].map(
            lambda u: (lambda im: (f"+{im['delta']}" if im and im["delta"] > 0
                                   else (str(im["delta"]) if im else "—")))(analyses.improvement(u)))
        st.dataframe(view.head(10), use_container_width=True, hide_index=True)
        st.caption("Improvement = latest score − first score for that page (re-evaluate after "
                   "completing tasks to grow it).")

# ---------------- Analyze ---------------- #
with tab_analyze:
    a1, a2 = st.columns([5, 1])
    url = a1.text_input("Page URL", placeholder="https://bigul.co/blog/...", key="analyze_url")
    go = a2.button("🚀 Evaluate", type="primary", use_container_width=True)
    saved = analyses.load_analysis(url) if url else None
    if saved and not go:
        cc1, cc2 = st.columns([3, 1])
        cc1.info(f"A saved analysis from {saved.get('ts','')[:16]} exists for this URL. "
                 "Open it free, or Evaluate to refresh (spends).")
        if cc2.button("📂 Open saved (no spend)", use_container_width=True):
            st.session_state.result = analyses.to_res(saved)

    reeval_url = st.session_state.pop("reeval_url", None)   # from the Re-evaluate button
    if reeval_url and not (go and url):
        url, go = reeval_url, True

    if go and url:
        external = None
        if ext_file is not None:
            try:
                external = json.loads(ext_file.getvalue().decode("utf-8"))
            except Exception as e:
                st.warning(f"Could not read competitive bundle: {e}")
        dfs_cost = 0.0
        if use_dfs and dfs_sel:
            with st.spinner("Querying DataForSEO (paid)…"):
                tdom = dataforseo.domain_of(url)
                comps = [c.strip().replace("www.", "") for c in dfs_comp.split(",") if c.strip()]
                kw_method = "true_gap" if dfs_method.startswith("True") else "simple"
                if kw_method == "true_gap":
                    kw_competitor, our_target = (comps[0] if comps else ""), tdom
                elif dfs_scope == "Page-level":
                    kw_competitor = (dfs_comp_page.strip() or (comps[0] if comps else ""))
                    our_target = url
                else:
                    kw_competitor, our_target = (comps[0] if comps else ""), tdom
                try:
                    live = dataforseo.fetch_all(url, tdom, comps, dfs_loc, dfs_lang, dfs_kw, dfs_sel,
                                                kw_method=kw_method, kw_competitor=kw_competitor,
                                                our_target=our_target)
                    dfs_cost = float(live.get("_cost") or 0)
                    if live.get("_errors"):
                        st.warning("DataForSEO partial errors: " + json.dumps(live["_errors"])[:300])
                    external = merge_external(external, {k: v for k, v in live.items() if k != "_errors"})
                except Exception as e:
                    st.warning(f"DataForSEO call failed: {e}")
        try:
            with st.spinner("Fetching, scoring, evaluating, screenshotting…"):
                res = run_full_eval(url, model, use_web_search, brand_context,
                                    capture_shots, browser_ready, fetch_speed, external)
                st.session_state.result = res
                st.session_state.pop(f"tasks_{url}", None)   # rebuild tasks for fresh issues
                usage = getattr(core, "LAST_USAGE", {}) or {}
                st.session_state.last_spend = costs.record_run(
                    url, dfs_cost, costs.claude_cost(usage), usage, model)
                analyses.save_analysis(res)                  # persist -> no re-spend later
                if (st.session_state.get("saved_view") or {}).get("url") == url:
                    st.session_state.saved_view = analyses.to_res(analyses.load_analysis(url))
        except Exception as e:
            st.error(f"Could not evaluate the page: {e}")
            st.session_state.pop("result", None)
    elif go:
        st.warning("Paste a URL first.")

    ls = st.session_state.get("last_spend")
    if ls and url and ls.get("url") == url:
        s1, s2, s3 = st.columns(3)
        s1.metric("This run — DataForSEO", f"${ls['dataforseo']:.4f}")
        s2.metric("This run — Claude (est.)", f"${ls['claude']:.4f}",
                  help=f"{ls['in_tok']:,} in / {ls['out_tok']:,} out · {ls['model']}")
        s3.metric("This run — Total", f"${ls['total']:.4f}")

    res = st.session_state.get("result")
    if res:
        st.divider()
        render_results(res)
    else:
        st.caption("Paste a URL and hit Evaluate. Already analysed it? Just type the URL — "
                   "if it's saved you can open it free.")

# ---------------- Saved analyses ---------------- #
with tab_saved:
    st.markdown("### 🗂 Saved analyses — re-open with zero spend")
    md = analyses.meta_df()
    if md.empty:
        st.info("Nothing saved yet. Run an audit in the Analyze tab and it's stored here automatically.")
    else:
        st.dataframe(md, use_container_width=True, hide_index=True)
        urls = md["url"].tolist()
        pick = st.selectbox("Open a saved analysis", urls, key="saved_pick")
        oc1, oc2 = st.columns([1, 1])
        if oc1.button("📂 Open (no spend)", key="open_saved"):
            rec = analyses.load_analysis(pick)
            if rec:
                st.session_state.saved_view = analyses.to_res(rec)
        if oc2.button("🗑 Delete", key="del_saved"):
            analyses.delete(pick)
            st.session_state.pop("saved_view", None)
            st.rerun()
        sv = st.session_state.get("saved_view")
        if sv:
            st.divider()
            render_results(sv)

# ---------------- Tasks ---------------- #
with tab_tasks:
    st.markdown("### ✅ All tasks across pages")
    with st.expander("What an SEO marketer should do — and what this tool covers"):
        st.dataframe(tasklib.coverage_df(), use_container_width=True, hide_index=True)
    allt = tasklib.all_tasks()
    if not allt:
        st.info("No tasks yet — analyse (or open) a page to generate page-wise tasks.")
    else:
        df = pd.DataFrame(allt)
        done = int((df["status"] == "Done").sum())
        p0_open = int(((df["priority"] == "P0") & (df["status"] != "Done")).sum())
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total tasks", len(df))
        m2.metric("Done", done)
        m3.metric("Open", len(df) - done)
        m4.metric("P0 open", p0_open)
        overall = (done / len(df) * 100) if len(df) else 0
        st.progress(int(overall), text=f"Overall completion {overall:.0f}%  ·  {done}/{len(df)} done")

        pp = tasklib.page_progress()
        if not pp.empty:
            with st.expander("Progress by page", expanded=True):
                st.dataframe(
                    pp, use_container_width=True, hide_index=True,
                    column_config={"pct": st.column_config.ProgressColumn(
                        "completion", format="%d%%", min_value=0, max_value=100)})

        pages = sorted(df["page"].unique().tolist())
        f1, f2, f3 = st.columns(3)
        sel_pages = f1.multiselect("Page", pages, default=pages)
        sel_status = f2.multiselect("Status", ["Todo", "In progress", "Done"],
                                    default=["Todo", "In progress", "Done"])
        sel_prio = f3.multiselect("Priority", ["P0", "P1", "P2"], default=["P0", "P1", "P2"])
        fdf = df[df["page"].isin(sel_pages) & df["status"].isin(sel_status)
                 & df["priority"].isin(sel_prio)].reset_index(drop=True)

        bk = fdf["key"].tolist()
        ba, bb, bc = st.columns([1, 1, 2])
        if ba.button("✅ Mark filtered Done", disabled=not bk):
            tasklib.bulk_set_status(bk, "Done"); st.rerun()
        if bb.button("↩️ Reset filtered to Todo", disabled=not bk):
            tasklib.bulk_set_status(bk, "Todo"); st.rerun()
        bc.caption(f"{len(fdf)} task(s) shown. Edits below **auto-save** to all pages.")

        cols = ["key", "page"] + tasklib.DISPLAY_COLS
        for c in cols:
            if c not in fdf.columns:
                fdf[c] = ""
        base = fdf[cols].copy()
        edited = st.data_editor(
            base, hide_index=True, use_container_width=True, key="tasks_editor",
            column_order=["page"] + tasklib.DISPLAY_COLS,
            disabled=[c for c in (["page"] + tasklib.DISPLAY_COLS) if c not in ("status", "notes")],
            column_config={
                "task": st.column_config.TextColumn("task", width="large"),
                "status": st.column_config.SelectboxColumn(
                    "status", options=["Todo", "In progress", "Done"], required=True),
                "notes": st.column_config.TextColumn("notes", width="medium")})
        updates = {}                       # auto-save: diff edited vs base, persist immediately
        for i in range(len(base)):
            k = base.iloc[i]["key"]
            ns, nn = edited.iloc[i]["status"], edited.iloc[i]["notes"]
            if ns != base.iloc[i]["status"] or (nn or "") != (base.iloc[i]["notes"] or ""):
                updates[k] = {"status": ns, "notes": nn}
        if updates:
            tasklib.apply_updates(updates)
            st.toast(f"Saved {len(updates)} update(s)")
            st.rerun()

        stamp = datetime.now().strftime("%d%b%Y")
        d1, d2 = st.columns(2)
        d1.download_button("⬇️ Task Report (Excel)", data=tasklib.to_excel_bytes(allt),
                           file_name=f"SEO_TaskReport_{stamp}.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        d2.download_button("⬇️ Task Report (Markdown)",
                           data=tasklib.to_markdown(allt, "SEO Task Report — all pages").encode("utf-8"),
                           file_name=f"SEO_TaskReport_{stamp}.md", mime="text/markdown")

# ---------------- Spend ---------------- #
with tab_spend:
    st.markdown("### 💰 API spend")
    gt = costs.grand_total()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total spend", f"${gt['total']:.4f}")
    m2.metric("DataForSEO", f"${gt['dataforseo']:.4f}")
    m3.metric("Claude (est.)", f"${gt['claude']:.4f}")
    m4.metric("Runs", gt["runs"])
    st.caption("DataForSEO is the exact API cost; Claude is estimated from tokens "
               "(edit PRICES in costs.py to match your plan).")
    ds = costs.date_summary()
    if not ds.empty:
        st.markdown("#### By date")
        st.bar_chart(ds.set_index("date")[["dataforseo", "claude"]])
    sc1, sc2 = st.columns(2)
    cps, cds = costs.page_summary(), costs.date_summary()
    with sc1:
        st.markdown("**Spend by page**")
        st.dataframe(cps if not cps.empty else pd.DataFrame([{"info": "no spend yet"}]),
                     use_container_width=True, hide_index=True)
    with sc2:
        st.markdown("**Spend by date**")
        st.dataframe(cds if not cds.empty else pd.DataFrame([{"info": "no spend yet"}]),
                     use_container_width=True, hide_index=True)
    rdf = costs.runs_df()
    if not rdf.empty:
        with st.expander("All runs"):
            st.dataframe(rdf, use_container_width=True, hide_index=True)
    stamp = datetime.now().strftime("%d%b%Y")
    st.download_button("⬇️ Spend report (Excel)", data=costs.to_excel_bytes(),
                       file_name=f"SEO_Spend_{stamp}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
