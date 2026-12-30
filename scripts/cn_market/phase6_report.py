"""A self-contained retrospective view. No remote scripts or raw bulletin text."""

import json
from pathlib import Path


def render(rows, review, audit):
    days = []
    for r, q in zip(rows, review["rows"], strict=True):
        reports = r["news"]["reports"]
        leads = [{**e, "url": reports[e["date"]]["url"]} for e in r["review"]["leads"]]
        days.append(
            {
                "day": r["day"],
                "window": r["window"],
                "frame": r["frame"],
                "picks": r["picks"],
                "leads": leads,
                "note": r["review"]["note"],
                "comment": q,
                "missing": r["news"]["missing"],
                "sources": {k: v["url"] for k, v in reports.items() if v},
            }
        )
    payload = json.dumps({"days": days, "audit": audit}, ensure_ascii=False, allow_nan=False)
    return (
        Path(__file__)
        .with_name("phase6.html")
        .read_text("utf8")
        .replace("__DATA__", payload.replace("<", "\\u003c"))
    )
