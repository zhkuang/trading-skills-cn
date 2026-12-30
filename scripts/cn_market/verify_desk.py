"""Exercise the installed CLI against the sealed phase-six archive, without networking."""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .package_skill import NAME, build
from .phase6 import daily_rows, load
from .research import read_snapshot
from .source import digest, encoded


def require(condition, key):
    if not condition:
        raise ValueError(f"日常工作台验收失败 {key}")


def verify(root, book):
    market = root / "phase4-input/market"
    news = root / "phase6-news"
    old = root / "phase6"
    rows, seal = daily_rows(old)
    review = read_snapshot(old / "review")
    audit = load(old / "results/audit.json")
    require(seal["daily"] == review["daily"] and digest(review) == audit["review"], "review")
    require(not book.exists(), "使用新的账本目录")
    with TemporaryDirectory() as temp:
        base = Path(temp)
        first, second = base / "first.zip", base / "second.zip"
        build(first)
        build(second)
        require(first.read_bytes() == second.read_bytes(), "package")
        with ZipFile(first) as z:
            z.extractall(base)
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in ("SYSTEMROOT", "TEMP", "TMP", "PATH", "WINDIR")
        }

        def cli(action, day, *args):
            cmd = [
                sys.executable,
                "-I",
                "-B",
                "-X",
                "utf8",
                base / NAME / "scripts/daily.py",
                action,
                day,
                "--book",
                book,
                *args,
            ]
            if action != "close":
                cmd.extend(["--market", market])
            subprocess.run(cmd, cwd=base, env=env, check=True, stdout=subprocess.DEVNULL)

        for row, decision in zip(rows, review["rows"], strict=True):
            day = row["day"]
            folder = book / day
            cli("open", day, "--mode", "replay", "--news", news)
            (folder / "ideas.json").write_bytes(encoded(row["review"]))
            cli("scan", day)
            result = read_snapshot(folder / "scan")
            require(
                all(result["row"][k] == row[k] for k in ("frame", "review", "picks", "cutoff")), day
            )
            require(result["updates"] == audit["updates"][day], "updates " + day)
            draft = load(folder / "review.json")
            lead = next(
                (x for x in row["review"]["leads"] if x["industry"] == decision["watch"]), None
            )
            draft.update(
                decision,
                against=lead["against"] if lead else "旧记录未单列对应反证，保留原判断。",
                next=lead["verify"] if lead else "回放验收不补写当时的检查计划。",
            )
            (folder / "review.json").write_bytes(encoded(draft))
            cli("close", day)
            entry = read_snapshot(folder / "decision")
            require(entry["blocks"] and entry["allow_trade"] is False, day)
        cli("week", "20260123", "--since", "20260119")
        early = read_snapshot(book / "reviews/20260119-20260123")
        require(len(early["pending"]) == 5 and not early["windows"], "pending")
        cli("week", "20260710", "--since", "20260119")
        final = read_snapshot(book / "reviews/20260119-20260710")
        require(not final["pending"], "maturity")
        for w, ref in zip(final["windows"], audit["windows"], strict=True):
            require(dict(w["summary"], dates=w["days"]) == ref, "windows")
            require(w["paths"] == [audit["outcomes"][d] for d in w["days"]], "paths")
        print(
            "verified",
            len(rows),
            "sessions",
            sum(len(w["summary"]["episodes"]) for w in final["windows"]),
            "episodes",
            sum(w["summary"]["totals"]["both"]["captured"] for w in final["windows"]),
            "captured",
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("book", type=Path)
    cli.add_argument("--root", type=Path, default=Path("state/cn"))
    args = cli.parse_args()
    verify(args.root.resolve(), args.book.resolve())
