"""Third-stage inputs. The first window reuses the original sealed index delivery."""

from .extend import collect_jobs, load_jobs
from .phase2_data import plan as prior_plan
from .source import digest

START, END = "20250301", "20260131"
FUNDS = {"swap": "512880.SH", "debt": "516950.SH"}


def plan():
    for key, code in FUNDS.items():
        for tag, api in (
            ("product", "fund_daily"),
            ("factor", "fund_adj"),
            ("limits", "etf_limit"),
            ("holdings", "fund_portfolio"),
        ):
            holdings = tag == "holdings"
            yield (
                key + "_" + tag,
                api,
                {
                    "ts_code": code,
                    "start_date": "20240801" if holdings else "20240901",
                    "end_date": "20241031" if holdings else "20250127",
                },
                "ts_code,ann_date,end_date,symbol,mkv" if holdings else "",
            )
    for name, api, params, fields in prior_plan("scan"):
        if "start_date" in params:
            params = {**params, "start_date": START, "end_date": END}
        yield name, api, params, fields


def batch(folder, *, online=False, sources=None):
    jobs = list(plan())
    if online:
        return collect_jobs(folder, jobs, digest(jobs))
    return load_jobs(folder, jobs, digest(jobs), sources=sources)
