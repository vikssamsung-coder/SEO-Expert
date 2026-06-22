"""
analyses.py — persist completed audits so a page can be reviewed again later
WITHOUT re-running the model or paid APIs (no re-spend).

Stores the latest analysis per URL in analysis_store.json: the parsed AI audit,
technical checks, normalised issues, signals, free PSI/CrUX, the DataForSEO
bundle, the located boxes, and (optionally) the screenshot as base64.
"""

import os
import json
import base64
from datetime import datetime, timezone
import pandas as pd

_DIR = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(_DIR, "analysis_store.json")
_MAX_PNG = 2_000_000   # don't store screenshots larger than ~2 MB


def _load():
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save(store):
    try:
        with open(STORE, "w", encoding="utf-8") as f:
            json.dump(store, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def save_analysis(res: dict) -> dict:
    ai = res.get("ai") or {}
    png = res.get("png")
    png_b64 = ""
    if png and len(png) <= _MAX_PNG:
        png_b64 = base64.b64encode(png).decode("ascii")
    ts = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    score = ai.get("overall_score")
    store = _load()
    prev = store.get(res["url"]) or {}
    history = list(prev.get("history") or [])
    if score is not None:
        history.append({"ts": ts, "score": score})
    rec = {
        "url": res["url"],
        "ts": ts,
        "model": res.get("model", ""),
        "score": score,
        "verdict": ai.get("verdict", ""),
        "sig": {k: v for k, v in (res.get("sig") or {}).items() if k != "body_text"},
        "ai": ai,
        "raw": res.get("raw", ""),
        "tech": res.get("tech") or [],
        "issues": res.get("issues") or [],
        "psi": res.get("psi"),
        "crux": res.get("crux"),
        "bundle": {k: v for k, v in (res.get("bundle") or {}).items() if k != "pages"},
        "boxes": res.get("boxes") or {},
        "png_b64": png_b64,
        "history": history,
    }
    store[res["url"]] = rec
    _save(store)
    return rec


def score_history(url: str):
    rec = _load().get(url) or {}
    return rec.get("history") or []


def improvement(url: str):
    """First vs latest score for a URL across evaluations."""
    h = score_history(url)
    scores = [x["score"] for x in h if x.get("score") is not None]
    if not scores:
        return None
    first, latest = scores[0], scores[-1]
    return {"first": first, "latest": latest, "delta": latest - first, "evals": len(scores)}


def load_analysis(url: str):
    return _load().get(url)


def to_res(rec: dict) -> dict:
    """Reconstruct a render-ready result dict from a stored record."""
    png = base64.b64decode(rec["png_b64"]) if rec.get("png_b64") else None
    boxes = {int(k): v for k, v in (rec.get("boxes") or {}).items()}
    return {
        "url": rec["url"], "sig": rec.get("sig") or {}, "ai": rec.get("ai"),
        "raw": rec.get("raw", ""), "tech": rec.get("tech") or [],
        "issues": rec.get("issues") or [], "png": png, "boxes": boxes,
        "shot_error": "", "n_targets": 0, "browser_ready": False,
        "psi": rec.get("psi"), "crux": rec.get("crux"),
        "bundle": rec.get("bundle") or {}, "model": rec.get("model", ""),
        "_saved_ts": rec.get("ts", ""), "_from_store": True,
    }


def list_meta():
    store = _load()
    rows = []
    for u, r in store.items():
        iss = r.get("issues") or []
        rows.append({
            "url": u, "date": (r.get("ts", "") or "")[:10], "ts": r.get("ts", ""),
            "score": r.get("score"), "issues": len(iss),
            "P0": sum(1 for i in iss if i.get("severity") == "P0"),
            "model": r.get("model", ""), "verdict": (r.get("verdict", "") or "")[:90],
        })
    return sorted(rows, key=lambda x: x["ts"], reverse=True)


def meta_df():
    rows = list_meta()
    cols = ["url", "date", "score", "issues", "P0", "model", "verdict"]
    if not rows:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(rows)[cols]


def delete(url):
    store = _load()
    store.pop(url, None)
    _save(store)


def count():
    return len(_load())
