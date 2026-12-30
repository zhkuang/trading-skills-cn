"""Standalone retrospective reader. Future data are only in the results directory."""

import json
from pathlib import Path


def render(frames, audit):
    value = json.dumps({"frames": frames, "audit": audit}, ensure_ascii=False, allow_nan=False)
    return (
        Path(__file__)
        .with_name("phase5.html")
        .read_text("utf8")
        .replace("__DATA__", value.replace("<", "\\u003c"))
    )
