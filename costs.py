"""
costs.py — API spend tracker for the Bigul evaluator.

DataForSEO cost is the EXACT value the API returns per run (cents-accurate).
Claude cost is ESTIMATED from token usage × the rates in PRICES below — edit
PRICES to match your Anthropic plan. Each audit appends one record to
cost_store.json; the app shows page-wise and date-wise spend plus a grand total.
"""

import io
import os
import json
from datetime import datetime, timezone
import pandas as pd

_DIR = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(_DIR, "cost_store.json")

# USD per 1,000,000 tokens — EDIT to match your current Anthropic pricing.
PRICES = {
    "claude-sonnet-4-6": {"in": 3.0, "out": 15.0},
    "claude-opus-4-8":   {"in": 15.0, "out": 75.0},
    "_default":          {"in": 3.0, "out": 15.0},
}


def claude_cost(usage: dict) -> float:
    if not usage:
        return 0.0
    p = PRICES.get(usage.get("model", ""), PRICES["_default"])
    cin = (usage.get("input_tokens", 0) or 0) / 1_000_000 * p["in"]
    cout = (usage.get("output_tokens", 0) or 0) / 1_000_000 * p["out"]
    return round(cin + cout, 6)


# --------------------------------------------------------------------------- #
# persistence
# --------------------------------------------------------------------------- #
def _load():
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save(rows):
    try:
        with open(STORE, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def record_run(url: str, dataforseo: float, claude: float, usage: dict, model: str = "") -> dict:
    now = datetime.now(timezone.utc).astimezone()
    rec = {
        "ts": now.isoformat(timespec="seconds"),
        "date": now.strftime("%Y-%m-%d"),
        "url": url,
        "dataforseo": round(float(dataforseo or 0), 6),
        "claude": round(float(claude or 0), 6),
        "total": round(float(dataforseo or 0) + float(claude or 0), 6),
        "model": (usage or {}).get("model", model),
        "in_tok": (usage or {}).get("input_tokens", 0),
        "out_tok": (usage or {}).get("output_tokens", 0),
    }
    rows = _load()
    rows.append(rec)
    _save(rows)
    return rec


# --------------------------------------------------------------------------- #
# summaries
# --------------------------------------------------------------------------- #
def _df():
    rows = _load()
    if not rows:
        return pd.DataFrame(columns=["ts", "date", "url", "dataforseo", "claude",
                                     "total", "model", "in_tok", "out_tok"])
    return pd.DataFrame(rows)


def page_summary() -> pd.DataFrame:
    df = _df()
    if df.empty:
        return df
    g = (df.groupby("url")
           .agg(runs=("total", "size"),
                dataforseo=("dataforseo", "sum"),
                claude=("claude", "sum"),
                total=("total", "sum"))
           .reset_index()
           .sort_values("total", ascending=False))
    for c in ("dataforseo", "claude", "total"):
        g[c] = g[c].round(4)
    return g


def date_summary() -> pd.DataFrame:
    df = _df()
    if df.empty:
        return df
    g = (df.groupby("date")
           .agg(runs=("total", "size"),
                dataforseo=("dataforseo", "sum"),
                claude=("claude", "sum"),
                total=("total", "sum"))
           .reset_index()
           .sort_values("date", ascending=False))
    for c in ("dataforseo", "claude", "total"):
        g[c] = g[c].round(4)
    return g


def grand_total() -> dict:
    df = _df()
    if df.empty:
        return {"runs": 0, "dataforseo": 0.0, "claude": 0.0, "total": 0.0}
    return {"runs": int(len(df)),
            "dataforseo": round(df["dataforseo"].sum(), 4),
            "claude": round(df["claude"].sum(), 4),
            "total": round(df["total"].sum(), 4)}


def runs_df() -> pd.DataFrame:
    """All recorded runs, newest first (for the Spend tab)."""
    df = _df()
    if df.empty:
        return df
    return df.sort_values("ts", ascending=False).reset_index(drop=True)


def to_excel_bytes() -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        ps, ds, raw = page_summary(), date_summary(), _df()
        (ps if not ps.empty else pd.DataFrame([{"info": "no spend yet"}])
         ).to_excel(xw, sheet_name="By Page", index=False)
        (ds if not ds.empty else pd.DataFrame([{"info": "no spend yet"}])
         ).to_excel(xw, sheet_name="By Date", index=False)
        (raw if not raw.empty else pd.DataFrame([{"info": "no spend yet"}])
         ).to_excel(xw, sheet_name="All Runs", index=False)
    return buf.getvalue()
