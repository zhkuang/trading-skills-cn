"""Inputs for the frozen 2026 panel. News batches are separate from prices."""

import json
from datetime import date, datetime, timedelta

from .extend import collect_jobs, load_jobs
from .phase2_data import plan as original
from .source import digest, validate_table, write_once

START, END = "20260101", "20261023"
ANCHORS = tuple(
    "20260202 20260302 20260323 20260413 20260430 20260525 20260615 20260706 20260727 20260817 20260907 20260928".split()
)


def news_date(day):
    return (date.fromisoformat(day) - timedelta(days=1)).strftime("%Y%m%d")


def plan(scope):
    if scope == "news":
        for anchor in ANCHORS:
            yield anchor, "cctv_news", {"date": news_date(anchor)}, "date,title"
    elif scope == "market":
        for name, api, params, fields in original("scan"):
            if "start_date" in params:
                params = {**params, "start_date": START, "end_date": END}
            yield name, api, params, fields
    else:
        raise ValueError("unknown batch")


def seal_news(root):
    """Close an interrupted news batch explicitly. Never do this for market data."""
    folder = root / "news"
    folder.mkdir(parents=True, exist_ok=True)
    jobs, files, missing = [], {}, []
    for job in plan("news"):
        name, api, params, fields = job
        path = folder / (name + ".json")
        if not path.exists():
            missing.append(name)
            continue
        e = json.loads(path.read_text("utf8"))
        rows = validate_table(e["data"], fields)
        if (
            (e["api"], e["params"], e["fields"]) != (api, params, fields)
            or datetime.fromisoformat(e["retrieved_at"]).tzinfo is None
            or not rows
            or any(r["date"] != params["date"] for r in rows)
        ):
            raise ValueError("invalid news input")
        files[name] = digest(e)
        jobs.append(job)
    write_once(
        folder / "manifest.json",
        {
            "version": 1,
            "base": digest(jobs),
            "files": files,
            "missing": missing,
        },
    )
    return missing


def batch(scope, root, *, online=False, sources=None):
    jobs = list(plan(scope))
    if online:
        return collect_jobs(root / scope, jobs, digest(jobs))
    if scope == "news":
        folder = root / scope
        manifest = json.loads((folder / "manifest.json").read_text("utf8"))
        missing = manifest.get("missing", [])
        if missing != [j[0] for j in jobs if j[0] not in manifest["files"]] or any(
            (folder / (key + ".json")).exists() for key in missing
        ):
            raise ValueError("inconsistent missing news")
        jobs = [job for job in jobs if job[0] not in missing]
    return load_jobs(root / scope, jobs, digest(jobs), sources=sources)
