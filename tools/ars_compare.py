#!/usr/bin/env python3
"""Audit our copy and the original site, and write a comparison JSON.

Usage: python3 tools/ars_compare.py <mine> <baseline> --out site/agent-readiness.json
"""
import argparse
import datetime as dt
import json
import sys

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ars_audit import audit  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mine")
    ap.add_argument("baseline")
    ap.add_argument("--out", default="site/agent-readiness.json")
    a = ap.parse_args()

    mine = audit(a.mine)
    base = audit(a.baseline)
    data = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "site": mine,
        "baseline": base,
        "delta": mine["score"] - base["score"],
        "rung_delta": [
            {"id": m["id"], "delta": m["score"] - b["score"]}
            for m, b in zip(mine["rungs"], base["rungs"])
        ],
        "gains": [
            {"id": m["id"], "fr": m["fr"], "en": m["en"],
             "mine": m["points"], "base": b["points"], "delta": m["points"] - b["points"]}
            for m, b in zip(mine["checks"], base["checks"])
            if m["points"] != b["points"]
        ],
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"mine {mine['score']} / baseline {base['score']} / delta {data['delta']:+d}")


if __name__ == "__main__":
    main()
