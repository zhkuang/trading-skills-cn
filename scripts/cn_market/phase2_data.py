"""Bounded requests for the registered historical windows."""

from .extend import collect_jobs, load_jobs
from .market_batch import BENCHMARKS as BENCHMARKS
from .market_batch import jobs_for
from .source import digest

START, END = "20240401", "20250331"
FUNDS = {
    "housing": ("512200.SH", "20240401", "20240628"),
    "travel": ("159766.SZ", "20240701", "20240923"),
    "selected": ("512720.SH", "20250101", "20250331"),
}


def plan(scope):
    if scope == "scan":
        yield from jobs_for(START, END)
        return
    code, start, end = FUNDS[scope]
    for key, api in (("product", "fund_daily"), ("limits", "etf_limit"), ("factor", "fund_adj")):
        yield key, api, {"ts_code": code, "start_date": start, "end_date": end}, ""
    yield (
        "holdings",
        "fund_portfolio",
        {"ts_code": code, "start_date": start, "end_date": end},
        "ts_code,ann_date,end_date,symbol,mkv",
    )


def batch(scope, folder, *, online=False, sources=None):
    jobs = list(plan(scope))
    if online:
        return collect_jobs(folder, jobs, digest(jobs))
    return load_jobs(folder, jobs, digest(jobs), sources=sources)
