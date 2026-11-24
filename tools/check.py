#!/usr/bin/env python3
"""Check inventory.json for mistakes. Run after any edit:  python3 tools/check.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ["id", "name", "category", "quantity", "location", "part_number", "summary", "description",
            "specs", "tags", "photos", "confidence", "review", "order", "notes"]

data = json.loads((ROOT / "inventory.json").read_text(encoding="utf-8"))
cats = {c["name"]: c["prefix"] for c in data["categories"]}
problems, seen = [], set()
for it in data["items"]:
    iid = it.get("id", "?")
    for k in REQUIRED:
        if k not in it:
            problems.append(f"{iid}: missing field '{k}'")
    if iid in seen:
        problems.append(f"{iid}: duplicate id")
    seen.add(iid)
    cat = it.get("category")
    if cat not in cats:
        problems.append(f"{iid}: unknown category '{cat}'")
    elif not re.fullmatch(re.escape(cats[cat]) + r"-\d{3}", iid):
        problems.append(f"{iid}: id should look like {cats[cat]}-NNN for category '{cat}'")
    if not isinstance(it.get("quantity"), int) or it["quantity"] < 0:
        problems.append(f"{iid}: quantity must be a whole number >= 0")
    if it.get("confidence") not in ("high", "medium", "low"):
        problems.append(f"{iid}: confidence must be high, medium or low")
    for ph in it.get("photos", []):
        if not (ROOT / ph["file"]).is_file():
            problems.append(f"{iid}: photo file missing: {ph['file']}")

print("\n".join(problems) if problems else f"OK: {len(data['items'])} items")
sys.exit(1 if problems else 0)
