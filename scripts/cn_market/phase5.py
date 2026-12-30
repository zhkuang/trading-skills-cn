"""Reconstruct the retail documents as seen on successive observation dates."""

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from . import phase3_data, phase5_data
from .research import numeric, read_snapshot, save_snapshot, series
from .scan import at_day, prepare
from .source import digest

AUTO = "801880.SI"
MONTHS = [f"2025{i:02d}" for i in range(7, 13)]
REGISTER = Path(__file__).resolve().parents[2] / "docs/internal/cases/phase5-retail.json"
STAGES = ("forecast", "analysis", "ranking")
NOTES = REGISTER.with_name("phase5-interpretation.json")


def validate(rows):
    if [r["month"] for r in rows] != MONTHS:
        raise ValueError("need six consecutive months")
    seen = set()
    last = ""
    for row in rows:
        for stage in STAGES:
            item = row[stage]
            pub = item["published"]
            month = row["month"]
            expected = month
            if stage != "forecast":
                expected = (date.fromisoformat(month + "28") + timedelta(days=4)).strftime("%Y%m")
            if (
                date.fromisoformat(pub).strftime("%Y%m%d") != pub
                or pub[:6] != expected
                or pub <= last
                or item["source"] in seen
                or type(item["source"]) is not int
            ):
                raise ValueError("wrong publication order or source")
            last = pub
            seen.add(item["source"])
            total = item["total"]
            if total is not None and (not numeric(total) or total <= 0):
                raise ValueError("invalid retail volume")
            if stage != "analysis":
                ev = item["nev"]
                if ev is not None and (
                    not numeric(ev) or ev < 0 or (total is not None and ev > total)
                ):
                    raise ValueError("invalid component")
            if stage == "ranking" and item["yoy"] is not None and not numeric(item["yoy"]):
                raise ValueError("invalid year on year")
    return rows


def inputs(panel_dir, fund_dir):
    tables = phase3_data.batch(panel_dir)
    panel = prepare(tables, start=phase3_data.START, end=phase3_data.END)
    dates, names, _ = panel
    if names.get(AUTO) != "汽车":
        raise ValueError("unexpected sector")
    t = phase5_data.batch(fund_dir)
    prices = {k: series(t, k, phase5_data.ETF, dates) for k in t}
    return panel, prices


def next_day(dates, published):
    day = next((d for d in dates if d > published), None)
    if day is None or not dates or published < dates[0]:
        raise ValueError("publication outside calendar coverage")
    return day


def gap(value, reference):
    return round(value - reference, 6) if value is not None and reference is not None else None


def asof(panel, row, day):
    visible = {s: row[s] for s in STAGES if row[s]["published"] < day}
    if "forecast" not in visible:
        raise ValueError("not yet available")
    stage = next(reversed(visible))
    first = visible["forecast"]
    frame = at_day(*panel, day)
    sector = next(x for x in frame["ranking"] if x["code"] == AUTO)
    record = {
        "month": row["month"],
        "stage": stage,
        "day": day,
        "cutoff": day + " 20:00 Asia/Shanghai",
        "documents": visible,
        "sector": sector,
        "benchmarks": frame["benchmarks"],
        "breadth": frame["count"],
        "basis": "historical_public_reconstruction",
        "allow_trade": False,
    }
    if stage != "forecast":
        delta = gap(visible[stage]["total"], first["total"])
        record["gap"] = delta
        record["gap_pct"] = round(100 * delta / first["total"], 6) if delta is not None else None
    if stage == "ranking":
        final = visible[stage]
        record.update(
            nev_gap=gap(final["nev"], first["nev"]),
            revision=gap(final["total"], visible["analysis"]["total"]),
            criteria={
                "growth": final["yoy"] > 0 if final["yoy"] is not None else None,
                "beat": delta > 0 if delta is not None else None,
                "market": sector["met"],
            },
        )
    return record


def evidence(panel, rows):
    dates = panel[0]
    frames = []
    for row in validate(rows):
        event = {}
        for stage in STAGES:
            day = next_day(dates, row[stage]["published"])
            event[stage] = asof(panel, row, day)
            if event[stage]["stage"] != stage:
                raise ValueError("coincident releases")
        frames.append(event)
    return frames


def manifest(panel_dir, fund_dir, frames):
    return {
        "frames": digest(frames),
        "inputs": [
            digest(json.loads((d / "manifest.json").read_text("utf8")))
            for d in (panel_dir, fund_dir)
        ],
    }


def freeze(panel_dir, fund_dir, out):
    panel, _ = inputs(panel_dir, fund_dir)
    rows = json.loads(REGISTER.read_text("utf8"))
    frames = evidence(panel, rows)
    out.mkdir(parents=True, exist_ok=False)
    for event in frames:
        for s, f in event.items():
            save_snapshot(f, out / f["month"] / s)
    meta = manifest(panel_dir, fund_dir, frames)
    save_snapshot(meta, out / "seal")
    print(len(frames) * len(STAGES), "snapshots", meta["frames"])


def checked(out):
    meta = read_snapshot(out / "seal")
    frames = [{s: read_snapshot(out / m / s) for s in STAGES} for m in MONTHS]
    if digest(frames) != meta["frames"]:
        raise ValueError("inconsistent snapshot set")
    return frames, meta


def lock(out, draft):
    _, meta = checked(out)
    rows = json.loads(draft.read_text("utf8"))
    if [r["month"] for r in rows] != MONTHS or any(
        not isinstance(r.get(k), str) or not r[k].strip()
        for r in rows
        for k in ("tension", "view", "next")
    ):
        raise ValueError("one documented interpretation per month required")
    save_snapshot({"evidence": digest(meta), "rows": rows}, out / "interpretation")


def main():
    parser = argparse.ArgumentParser(description="第五阶段 · 国内狭义乘用车零售")
    cmds = parser.add_subparsers(dest="command", required=True)
    cmds.add_parser("fetch").add_argument("fund", type=Path)
    review = cmds.add_parser("lock")
    review.add_argument("run", type=Path)
    review.add_argument("draft", type=Path, nargs="?", default=NOTES)
    for c in ("freeze", "score"):
        p = cmds.add_parser(c)
        p.add_argument("panel", type=Path)
        p.add_argument("fund", type=Path)
        p.add_argument("run", type=Path)
    args = parser.parse_args()
    if args.command == "fetch":
        phase5_data.batch(args.fund, online=True)
        if not (args.fund / "manifest.json").exists():
            parser.error("unsealed input, retry in same directory")
    elif args.command == "lock":
        lock(args.run, args.draft)
    elif args.command == "freeze":
        freeze(args.panel, args.fund, args.run)
    else:
        from .phase5_score import score

        score(args.panel, args.fund, args.run)


if __name__ == "__main__":
    main()
