"""Build a portable, deterministic local skill without credentials, state or case files."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

NAME = "cn-market-snapshot"
ROOT = Path(__file__).resolve().parents[2]
MODULES = (
    "v3",
    "v3_book",
    "v3_breadth",
    "v3_products",
    "v3_news",
    "v3_discovery",
    "v3_score",
    "daily",
    "desk_risk",
    "events",
    "instruments",
    "desk_v2",
    "trial",
    "trial_score",
    "extend",
    "market_batch",
    "persistence",
    "phase2_data",
    "phase6",
    "phase6_news",
    "phase6_score",
    "research",
    "scan",
    "source",
)


def build(target):
    source = ROOT / ".agents/skills" / NAME
    files = {
        key: (source / key).read_bytes()
        for key in (
            "SKILL.md",
            "agents/openai.yaml",
            "references/desk.md",
            "scripts/daily.py",
            "scripts/trial.py",
            "scripts/v3.py",
            "references/v3.md",
        )
    }
    # The frozen 3.1 archive used CRLF for this descriptor. Git checks it out as LF.
    descriptor = "agents/openai.yaml"
    files[descriptor] = files[descriptor].replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    for rel in ["evaluation_coverage.py", *(f"cn_market/{m}.py" for m in MODULES)]:
        files["runtime/scripts/" + rel] = (ROOT / "scripts" / rel).read_bytes()
    files["runtime/scripts/__init__.py"] = files["runtime/scripts/cn_market/__init__.py"] = b""
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(content).hexdigest()}  {key}\n" for key, content in sorted(files.items())
    ).encode()
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "x") as archive:
        for key, content in sorted(files.items()):
            item = ZipInfo(NAME + "/" + key)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, content, compress_type=ZIP_DEFLATED)
    print(target, hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "target", type=Path, nargs="?", default=Path("state/cn/release") / (NAME + ".zip")
    )
    build(cli.parse_args().target)
