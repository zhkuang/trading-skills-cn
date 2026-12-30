"""Additional daily evidence for the household pilot, separate from the original batch."""

import getpass
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from .research import calendar, domestic, normalize
from .source import GATEWAY, SPAN, SW, digest, encoded, load_batch, validate_table, write_once


def roster(tables, day, *, inclusive=True):
    # The provider has adjacent 29/30 July intervals. Preserve both boundary variants.
    eligible = {
        r["ts_code"]
        for r in tables["stocks_L"] + tables["stocks_D"]
        if domestic(r["ts_code"])
        and r["list_date"]
        and r["list_date"] <= day
        and (not r.get("delist_date") or r["delist_date"] > day)
    }
    result = {}
    for r in tables["industry_N"] + tables["industry_Y"]:
        end = r["out_date"]
        code = r["ts_code"]
        if r["l1_code"] != SW or not r["in_date"] or r["in_date"] > day or code not in eligible:
            continue
        if not end or end > day or (inclusive and end == day):
            if code in result and result[code] != r["l2_code"]:
                raise ValueError("overlapping classifications")
            result[code] = r["l2_code"]
    return result


def sector_codes():
    return [
        "801" + k + ".SI"
        for k in "010 030 040 050 080 110 120 130 140 150 160 170 180 200 210 230 710 720 730 740 750 760 770 780 790 880 890 950 960 970 980".split()
    ]


def plan(t):
    sw = sector_codes()
    codes = sorted(set().union(*(roster(t, d) for d in calendar(t))))
    yield "def", "index_classify", {"level": "L1", "src": "SW2021"}, "index_code,industry_name"
    for code in ["000905.SH", "000852.SH"]:
        yield (
            "index_" + code[:6],
            "index_daily",
            {"ts_code": code, **SPAN},
            "ts_code,trade_date,close,pct_chg",
        )
    for code in sw:
        if code != SW:
            yield (
                "sw_" + code[:6],
                "sw_daily",
                {"ts_code": code, **SPAN},
                "ts_code,trade_date,name,close,pct_change,amount",
            )
    for code in codes:
        yield (
            "stock_" + code[:6],
            "daily",
            {"ts_code": code, **SPAN},
            "ts_code,trade_date,pct_chg,amount",
        )
    yield "halts", "suspend_d", SPAN, "ts_code,trade_date,suspend_type"
    for d in ["20240830", "20240930"]:
        yield (
            "basket_" + d,
            "etf_sz_cons",
            {"ts_code": "159996.SZ", "trade_date": d},
            "ts_code,trade_date,con_code,qty",
        )
    for m, end in [("08", "31"), ("09", "30")]:
        yield (
            "weight_" + m,
            "index_weight",
            {
                "index_code": "930697.CSI",
                "start_date": "2024" + m + "01",
                "end_date": "2024" + m + end,
            },
            "index_code,trade_date,con_code,weight",
        )


def collect(base, folder):
    t = normalize(load_batch(base))
    collect_jobs(
        folder,
        list(plan(t)),
        digest(json.loads((Path(base) / "batch.json").read_text(encoding="utf8"))),
    )


def collect_jobs(folder, jobs, base_hash):
    import requests

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "manifest.json").exists():
        raise ValueError("Sealed batch")
    secret = os.getenv("TS_GATEWAY_KEY") or getpass.getpass("Gateway key: ").strip()
    if not secret or os.getenv("TS_GATEWAY_URL", GATEWAY) != GATEWAY:
        raise ValueError("Check endpoint or credential")
    lock = threading.Lock()

    def request(job):
        name, api, params, fields = job
        target = folder / (name + ".json")
        if target.exists():
            saved = json.loads(target.read_text(encoding="utf8"))
            if (saved["api"], saved["params"], saved["fields"]) != (api, params, fields):
                raise ValueError("wrong batch")
            if not validate_table(saved["data"], fields):
                raise ValueError("empty cached data")
            return True
        with lock:
            time.sleep(1.05)
        try:
            res = requests.post(
                GATEWAY,
                json={"api_name": api, "token": secret, "params": params, "fields": fields},
                timeout=(6, 32),
                allow_redirects=False,
            )
            data = res.json() if res.status_code == 200 else {}
            code = data.get("code", res.status_code)
            if code in (401, 403):
                raise PermissionError("Gateway authorization failed")
            if code == 429:
                with lock:
                    delay = res.headers.get("Retry-After", "")
                    time.sleep(max(int(delay) if delay.isdigit() else 0, 30))
            if code != 0:
                print(name, "gateway", code if type(code) is int else "invalid", flush=True)
                return False
            table = data["data"]
            records = validate_table(table, fields)
            if not records or (
                "ts_code" in params and any(r["ts_code"] != params["ts_code"] for r in records)
            ):
                print(name, "empty or mismatched instrument", flush=True)
                return False
            result = {
                "api": api,
                "params": params,
                "fields": fields,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "data": {"fields": table["fields"], "items": table["items"]},
            }
            if secret.encode() in encoded(result):
                raise ValueError("credential reflection")
            write_once(target, result)
            return True
        except (requests.RequestException, KeyError, TypeError, ValueError) as err:
            print(name, type(err).__name__, flush=True)
            return False

    pending = jobs
    for _ in range(4):
        with ThreadPoolExecutor(max_workers=4) as pool:
            pending = [
                job
                for job, success in zip(pending, pool.map(request, pending), strict=True)
                if not success
            ]
        print(len(jobs) - len(pending), "of", len(jobs), flush=True)
        if not pending:
            break
    if pending:
        print("incomplete, rerun to resume:", [q[0] for q in pending])
        return
    write_once(
        folder / "manifest.json",
        {
            "version": 1,
            "base": base_hash,
            "files": {
                q[0]: digest(json.loads((folder / (q[0] + ".json")).read_text(encoding="utf8")))
                for q in jobs
            },
        },
    )


def load_extension(base, folder, *, sources=None):
    t = normalize(load_batch(base))
    return load_jobs(
        folder,
        list(plan(t)),
        digest(json.loads((Path(base) / "batch.json").read_text(encoding="utf8"))),
        sources=sources,
    )


def load_jobs(folder, jobs, base_hash, *, sources=None):
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    if (
        manifest["version"] != 1
        or manifest["base"] != base_hash
        or set(manifest["files"]) != {j[0] for j in jobs}
    ):
        raise ValueError("wrong base batch")
    result = {}
    for name, api, params, fields in jobs:
        e = json.loads((folder / (name + ".json")).read_text(encoding="utf8"))
        if digest(e) != manifest["files"][name] or (e["api"], e["params"], e["fields"]) != (
            api,
            params,
            fields,
        ):
            raise ValueError("evidence mismatch: " + name)
        result[name] = validate_table(e["data"], fields)
        if not result[name] or datetime.fromisoformat(e["retrieved_at"]).tzinfo is None:
            raise ValueError("missing rows or timestamp: " + name)
        if sources is not None:
            sources[name] = {
                "api": api,
                "digest": manifest["files"][name],
                "rows": len(result[name]),
                "retrieved_at": e["retrieved_at"],
            }
    return result
