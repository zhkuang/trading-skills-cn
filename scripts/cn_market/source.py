"""Read-only base extraction. Additional daily requests live in extend.py."""

import getpass
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

GATEWAY = "https://tl.kaixin8.top/tushare/sdk"
DAY = "20240725"
ETF = "159996.SZ"
SW = "801110.SI"
BENCH = "000300.SH"
SPAN = {"start_date": "20240701", "end_date": "20240930"}
# Expected last page for this historical pilot. A full last page invalidates the
# cross-section rather than silently truncating a later, larger universe.
ROSTER_PAGES, ROSTER_SIZE = 12, 500
QUOTE_PAGES, QUOTE_SIZE = 36, 150


def queries():
    yield "calendar", "trade_cal", {"exchange": "SSE", **SPAN}, ""
    for flag in ("Y", "N"):
        yield "industry_" + flag, "index_member_all", {"l1_code": SW, "is_new": flag}, ""
    for i in range(ROSTER_PAGES):
        yield (
            f"active_{i}",
            "stock_basic",
            {"exchange": "", "list_status": "L", "offset": ROSTER_SIZE * i, "limit": ROSTER_SIZE},
            "ts_code,list_date,delist_date",
        )
    yield (
        "stocks_D",
        "stock_basic",
        {"exchange": "", "list_status": "D"},
        "ts_code,name,market,exchange,list_status,list_date,delist_date",
    )
    yield "suspensions", "suspend_d", {"trade_date": DAY}, ""
    for name, api, code in (
        ("sector", "sw_daily", SW),
        ("market", "index_daily", BENCH),
        ("product", "fund_daily", ETF),
        ("factor", "fund_adj", ETF),
        ("limits", "etf_limit", ETF),
    ):
        yield name, api, {"ts_code": code, **SPAN}, ""
    yield (
        "basket",
        "etf_sz_cons",
        {"ts_code": ETF, "trade_date": DAY},
        "ts_code,trade_date,con_code,qty,sub_flag",
    )
    yield "nav", "fund_nav", {"ts_code": ETF, "nav_date": DAY}, "ts_code,ann_date,nav_date,unit_nav"
    yield (
        "holdings",
        "fund_portfolio",
        {"ts_code": ETF, "start_date": "20240701", "end_date": "20240831"},
        "ts_code,ann_date,end_date,symbol,mkv",
    )
    yield (
        "weights",
        "index_weight",
        {"index_code": "930697.CSI", "start_date": "20240701", "end_date": "20240731"},
        "",
    )
    for i in range(QUOTE_PAGES):
        yield (
            f"quote_{i}",
            "daily",
            {"trade_date": DAY, "limit": QUOTE_SIZE, "offset": i * QUOTE_SIZE},
            "ts_code,trade_date,open,high,low,close,vol,pct_chg",
        )


def encoded(value):
    return (
        json.dumps(
            value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
        )
        + "\n"
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def write_once(path, value):
    with path.open("xb") as stream:
        stream.write(encoded(value))


def validate_table(data, fields):
    cols, rows = data["fields"], data["items"]
    if (
        not isinstance(cols, list)
        or not isinstance(rows, list)
        or not all(isinstance(c, str) for c in cols)
        or len(set(cols)) != len(cols)
        or any(not isinstance(row, list) or len(row) != len(cols) for row in rows)
        or (fields and not set(fields.split(",")).issubset(cols))
    ):
        raise ValueError("invalid table")
    return [dict(zip(cols, row, strict=True)) for row in rows]


def load_batch(folder):
    batch = json.loads((Path(folder) / "batch.json").read_text(encoding="utf8"))
    if batch["version"] != 1:
        raise ValueError("unsupported batch")
    records = {}
    for name, api, params, fields in queries():
        if name not in batch["files"]:
            continue
        entry = json.loads((Path(folder) / f"{name}.json").read_text(encoding="utf8"))
        if digest(entry) != batch["files"][name] or (
            entry["api"],
            entry["params"],
            entry["fields"],
        ) != (api, params, fields):
            raise ValueError(f"batch mismatch: {name}")
        validate_table(entry["data"], fields)
        records[name] = entry
    return records


def fetch(folder, attempts=3, *, previous=None):
    import requests

    url = os.getenv("TS_GATEWAY_URL", GATEWAY)
    if url != GATEWAY:
        raise ValueError("Only the reviewed HTTPS endpoint is supported.")
    key = os.getenv("TS_GATEWAY_KEY") or getpass.getpass("Gateway key: ").strip()
    if not key:
        raise ValueError("missing credential")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "batch.json").exists():
        raise ValueError("sealed batch: choose a new directory")
    files, failures = {}, {}
    prior = load_batch(previous) if previous else {}
    with requests.Session() as session:
        for name, api, params, fields in queries():
            dest = folder / (name + ".json")
            if name in prior and not dest.exists():
                write_once(dest, prior[name])
            if dest.exists():
                saved = json.loads(dest.read_text(encoding="utf8"))
                if (saved["api"], saved["params"], saved["fields"]) != (api, params, fields):
                    raise ValueError("cached request mismatch")
                validate_table(saved["data"], fields)
                files[name] = digest(saved)
                continue
            for attempt in range(attempts):
                time.sleep(1 if not attempt else 2**attempt)
                try:
                    r = session.post(
                        url,
                        json={"api_name": api, "params": params, "fields": fields, "token": key},
                        timeout=(6, 30),
                        allow_redirects=False,
                    )
                    body = r.json() if r.status_code == 200 else {}
                    if not isinstance(body, dict):
                        raise ValueError("invalid response")
                    code = body.get("code") if r.status_code == 200 else r.status_code
                    if code in (401, 403):
                        raise PermissionError("gateway authentication failed")
                    if type(code) is not int or code != 0:
                        failures[name] = code if type(code) is int else "bad_response"
                        if code == 429:
                            pause = r.headers.get("Retry-After", "")
                            time.sleep(max(30, int(pause) if pause.isdigit() else 30))
                        if code not in (429, 502, 503, 504):
                            break
                        continue
                    table = body["data"]
                    rows = validate_table(table, fields)
                    if not rows and name != "suspensions":
                        failures[name] = "empty"
                        continue
                    entry = {
                        "api": api,
                        "params": params,
                        "fields": fields,
                        "retrieved_at": datetime.now(timezone.utc).isoformat(),
                        "data": {"fields": table["fields"], "items": table["items"]},
                    }
                    if key.encode() in encoded(entry):
                        raise ValueError("credential reflected")
                    write_once(dest, entry)
                    files[name] = digest(entry)
                    failures.pop(name, None)
                    print(name, len(rows), flush=True)
                    break
                except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
                    failures[name] = type(exc).__name__
            if name in failures:
                print(name, "unavailable", failures[name], flush=True)
    write_once(
        folder / "batch.json", {"version": 1, "files": files, "failures": failures, "compact": True}
    )
    print("sealed", len(files), "missing", len(failures), flush=True)
