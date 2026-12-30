"""Run the bundled copy when installed, or the canonical sources in this checkout."""

import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
runtime = root / "runtime"
if not runtime.is_dir():
    if root.parent.name != "skills" or root.parent.parent.name != ".agents":
        raise SystemExit("缺少 runtime，请解压完整技能包")
    runtime = root.parents[2]
if not (runtime / "scripts/cn_market/daily.py").is_file():
    raise SystemExit("缺少研究脚本，请解压完整技能包")
sys.path.insert(0, str(runtime))

from scripts.cn_market.daily import main  # noqa: E402

if __name__ == "__main__":
    main()
