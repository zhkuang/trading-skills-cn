"""A-share case command. Only fetch and extend can use the network."""

import argparse
from pathlib import Path

from .extend import collect
from .report import build, daily_report
from .research import read_snapshot
from .source import fetch


def main():
    p = argparse.ArgumentParser(description="家电以旧换新 · 日频研究试点")
    sub = p.add_subparsers(dest="command", required=True)
    pull = sub.add_parser("fetch", help="只读获取案例原始批次")
    pull.add_argument("batch", type=Path)
    pull.add_argument("--previous", type=Path, help="复用已封存批次的有效分片")
    extend = sub.add_parser("extend", help="补取逐日行业和家电成员数据，支持断点续传")
    extend.add_argument("batch", type=Path)
    extend.add_argument("directory", type=Path)
    run = sub.add_parser("build", help="从本地批次生成冻结快照和事后对照")
    run.add_argument("batch", type=Path)
    run.add_argument("output", type=Path)
    run.add_argument("--daily", type=Path, help="已封存的逐日扩展批次")
    show = sub.add_parser("review", help="只读校验并重算一份快照的中文判断页")
    show.add_argument("snapshot", type=Path)
    args = p.parse_args()
    try:
        if args.command == "fetch":
            fetch(args.batch, previous=args.previous)
        elif args.command == "extend":
            collect(args.batch, args.directory)
            if not (args.directory / "manifest.json").exists():
                p.error("扩展批次尚未完成，原目录可续传")
        elif args.command == "build":
            build(args.batch, args.output, args.daily)
            print(args.output / "review.md")
        else:
            print(daily_report(read_snapshot(args.snapshot)), end="")
    except (ValueError, KeyError, OSError, TypeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
