"""Bounded product inputs for the retail study. Reuse the sealed phase 3 panel."""

from .extend import collect_jobs, load_jobs
from .source import digest

ETF = "516110.SH"
SPAN = {"ts_code": ETF, "start_date": "20250601", "end_date": "20260131"}


def plan():
    for name, api in (("product", "fund_daily"), ("factor", "fund_adj"), ("limits", "etf_limit")):
        yield name, api, SPAN.copy(), ""


def batch(folder, *, online=False):
    jobs = list(plan())
    if online:
        return collect_jobs(folder, jobs, digest(jobs))
    return load_jobs(folder, jobs, digest(jobs))
