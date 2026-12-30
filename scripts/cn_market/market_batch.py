"""Daily input contract. Only a complete calendar-aligned batch can be sealed."""

import getpass
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from .extend import load_jobs, sector_codes
from .research import calendar, numeric
from .source import GATEWAY, digest, encoded, validate_table, write_once

BENCHMARKS = ("000300.SH", "000905.SH", "000852.SH")
PROVIDERS = {
    "gateway": (GATEWAY, "TS_GATEWAY_KEY"),
    "pro": ("https://api.tushare.pro", "TUSHARE_TOKEN"),
}


def jobs_for(start, end):
    span = {"start_date": start, "end_date": end}
    yield "calendar", "trade_cal", {"exchange": "SSE", **span}, "cal_date,is_open"
    yield "def", "index_classify", {"level": "L1", "src": "SW2021"}, "index_code,industry_name"
    for code in (*BENCHMARKS, *sector_codes()):
        sw = code.endswith(".SI")
        yield (
            code[:6],
            "sw_daily" if sw else "index_daily",
            {"ts_code": code, **span},
            "ts_code,trade_date,open,close,amount," + ("pct_change" if sw else "pct_chg"),
        )


class Reader:
    """Do not send credentials to arbitrary hosts, redirect targets or a file provider."""

    def __init__(self, provider):
        self.url, self.variable = PROVIDERS[provider]
        if provider == "gateway" and os.getenv("TS_GATEWAY_URL", GATEWAY) != GATEWAY:
            raise ValueError("未登记的兼容网关")
        self.secret = None
        self.next_call = 0.0
        self.lock = threading.Lock()

    def __call__(self, api, params, fields):
        import requests

        with self.lock:
            if not self.secret:
                self.secret = (
                    os.getenv(self.variable)
                    or getpass.getpass(self.variable + " (hidden): ").strip()
                )
            if not self.secret:
                raise ValueError("数据源凭据为空")
            time.sleep(max(0, self.next_call - time.monotonic()))
            self.next_call = time.monotonic() + 1.05
        try:
            r = requests.post(
                self.url,
                json={"api_name": api, "params": params, "fields": fields, "token": self.secret},
                timeout=(6, 32),
                allow_redirects=False,
            )
            obj = r.json() if r.status_code == 200 else {}
            code = obj.get("code", r.status_code)
            if code == 429:
                with self.lock:
                    self.next_call = time.monotonic() + 30
            if code != 0:
                raise OSError("数据源未返回有效结果")
            data = obj["data"]
            result = {
                "api": api,
                "params": params,
                "fields": fields,
                "data": {"fields": data["fields"], "items": data["items"]},
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
            if self.secret.encode() in encoded(result):
                raise ValueError("拒绝保存包含凭据的响应")
            return result
        except (requests.RequestException, KeyError, TypeError, AttributeError, ValueError) as e:
            raise OSError("读取失败 " + api + " " + type(e).__name__) from None


def load(path):
    return json.loads(path.read_text("utf8"))


def check(entry, job, sessions=None, *, live=False):
    key, api, params, fields = job
    if (entry["api"], entry["params"], entry["fields"]) != (api, params, fields):
        raise ValueError("分片查询条件不一致 " + key)
    stamp = datetime.fromisoformat(entry["retrieved_at"])
    if stamp.tzinfo is None:
        raise ValueError("缺少采集时区")
    rows = validate_table(entry["data"], fields)
    if key == "calendar":
        first = date.fromisoformat(params["start_date"])
        length = (date.fromisoformat(params["end_date"]) - first).days + 1
        expected = {(first + timedelta(days=i)).strftime("%Y%m%d") for i in range(length)}
        if (
            length <= 0
            or len(rows) != length
            or {r["cal_date"] for r in rows} != expected
            or any(str(r["is_open"]) not in ("0", "1") for r in rows)
        ):
            raise ValueError("交易日历不完整")
        return calendar({"calendar": rows})
    if key == "def":
        if (
            len(rows) != 31
            or {r["index_code"] for r in rows} != set(sector_codes())
            or len({r["industry_name"] for r in rows}) != 31
            or any(
                not isinstance(r["industry_name"], str) or not r["industry_name"].strip()
                for r in rows
            )
        ):
            raise ValueError("申万分类异常")
        return
    col = "pct_change" if api == "sw_daily" else "pct_chg"
    if (
        len(rows) != len(sessions)
        or {r["trade_date"] for r in rows} != set(sessions)
        or any(
            r["ts_code"] != params["ts_code"]
            or not numeric(r[col])
            or any(not numeric(r[c]) or r[c] <= 0 for c in ("open", "close", "amount"))
            for r in rows
        )
    ):
        raise ValueError("日期、代码或量价不完整 " + key)
    if live and stamp < datetime.fromisoformat(sessions[-1] + "T15:00:00+08:00"):
        raise ValueError("行情采集早于收盘")


def replace_draft(path, entry):
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(encoded(entry))
    part = Path(tmp.name)
    try:
        if (path.parent / "manifest.json").exists():
            raise ValueError("已封存，需另开版本")
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def check_window(sessions, since, day, count):
    if not sessions or sessions[-1] != day:
        raise ValueError("截至日必须是批次最后一个交易日")
    if sum(d < since for d in sessions) < count:
        raise ValueError("历史不足，请提供更长的行情批次")


def inspect_batch(folder, day, since, count):
    start = load(folder / "calendar.json")["params"]["start_date"]
    tasks = list(jobs_for(start, day))
    load_jobs(folder, tasks, digest(tasks))
    sessions = None
    for job in tasks:
        value = check(load(folder / (job[0] + ".json")), job, sessions)
        if job[0] == "calendar":
            sessions = value
            check_window(sessions, since, day, count)
    return sessions


def acquire(folder, day, *, since=None, lookback=20, provider="gateway", pool=None, reader=None):
    """An offline export stays offline. Never implicitly refresh a sealed directory."""
    since = since or day
    count = max(10, lookback + 1)
    if not 1 <= lookback <= 200 or since > day:
        raise ValueError("复盘起点或回看长度无效")
    if pool is not None:
        if reader is not None or provider != "gateway":
            raise ValueError("本地导出不混用联网来源")
        pool = Path(pool)
        sessions = inspect_batch(pool, day, since, count)
        if folder.resolve() == pool.resolve():
            return sessions
        if (folder / "manifest.json").exists():
            if load(folder / "manifest.json") != load(pool / "manifest.json"):
                raise ValueError("本地批次已修订，请另开版本")
            return inspect_batch(folder, day, since, count)
        folder.mkdir(parents=True, exist_ok=True)
        manifest = load(pool / "manifest.json")
        for key, expected in manifest["files"].items():
            obj = load(pool / (key + ".json"))
            if digest(obj) != expected:
                raise ValueError("导出批次变化")
            replace_draft(folder / (key + ".json"), obj)
        write_once(folder / "manifest.json", manifest)
        return sessions
    folder.mkdir(parents=True, exist_ok=True)
    mark = folder / "manifest.json"
    if mark.exists():
        if load(mark).get("provider", "gateway") != provider:
            raise ValueError("来源不一致，请另开版本")
        return inspect_batch(folder, day, since, count)
    registration = folder / "request.json"
    spec = dict(day=day, since=since, lookback=lookback, provider=provider)
    if registration.exists():
        if load(registration) != spec:
            raise ValueError("取数计划已变，请另开目录")
    else:
        if any(folder.glob("*.json")):
            raise ValueError("旧版草稿来源不明，请另开目录")
        write_once(registration, spec)
    call = reader if reader is not None else Reader(provider)

    def ensure(job, dates=None):
        path = folder / (job[0] + ".json")
        if path.exists():
            try:
                return check(load(path), job, dates, live=True)
            except (ValueError, KeyError, TypeError, AttributeError, IndexError):
                pass
        entry = call(*job[1:])
        result = check(entry, job, dates, live=True)
        replace_draft(path, entry)
        return result

    # Only the calendar is probed until there is enough trading history.
    span = count * 2 + 7
    for _ in range(5):
        start = (date.fromisoformat(since) - timedelta(days=span)).strftime("%Y%m%d")
        tasks = list(jobs_for(start, day))
        dates = ensure(tasks[0])
        if day not in dates:
            raise ValueError("指定日期休市")
        if sum(d < since for d in dates) >= count:
            break
        span *= 2
    check_window(dates, since, day, count)

    def try_one(job):
        try:
            ensure(job, dates)
        except (ValueError, KeyError, TypeError, OSError, IndexError, AttributeError):
            return job[0]
        return None

    with ThreadPoolExecutor(max_workers=4) as pool_exec:
        missing = [name for name in pool_exec.map(try_one, tasks[1:]) if name]
    if missing:
        raise ValueError("批次未封存，再次 fetch 仅补缺漏分片 " + ", ".join(missing))
    files = {}
    for job in tasks:
        value = load(folder / (job[0] + ".json"))
        check(value, job, dates, live=True)
        files[job[0]] = digest(value)
    write_once(mark, dict(version=1, base=digest(tasks), provider=provider, files=files))
    return dates
