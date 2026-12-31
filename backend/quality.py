"""Review a proposed revision without changing source rows."""
from collections import Counter, defaultdict
import hashlib
import json

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .intake import FIELDS, require


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    edits: dict[int, dict[str, str]] = Field(default_factory=dict)
    exclude: list[int] = Field(default_factory=list)


class Approval(Review):
    token: str
    confirmed: StrictBool


def evaluate(repo, plan):
    source = repo.db.execute("SELECT mapping FROM datasets WHERE id=?", (repo.dataset_id,)).fetchone()
    mapping = json.loads(source[0])
    require({"columns", "defaults", "sha256"} <= mapping.keys(), "Dataset lacks a Phase 5 mapping.", 409)
    originals = repo.rows("original_records")
    numbers = {r["row_number"] for r in originals}
    skip = set(plan.exclude)
    require((skip | plan.edits.keys()) <= numbers and not skip.intersection(plan.edits),
            "Use known row numbers. Do not edit excluded rows.")
    rows, active, raw = [], {}, {}
    for item in originals:
        n = item["row_number"]
        payload = json.loads(item["payload"])
        original = {k: payload[v] for k, v in mapping["columns"].items()}
        values = dict.fromkeys(FIELDS, "") | mapping["defaults"] | original
        edits = plan.edits.get(n, {})
        require(edits.keys() <= set(FIELDS) and all(len(v) <= 4096 and "\x00" not in v for v in edits.values()),
                "Unknown correction field or invalid cell content.")
        proposed = values | edits
        rows.append(dict(row=n, original=values, proposed=proposed, excluded=n in skip,
                         errors=[], warnings=[]))
        if n not in skip:
            active[n] = proposed
            raw[n] = payload
    counts = Counter()

    def flag(n, category, message, warning=False):
        counts[category] += 1
        rows[n-1]["warnings" if warning else "errors"].append(message)

    groups = defaultdict(list)
    names = defaultdict(set)
    existing = {s["identifier"]: s["name"] for s in repo.rows("students")}
    scores = defaultdict(list)
    for n, r in active.items():
        for key in FIELDS:
            val = r[key]
            if not val.strip():
                if key != "attendance" or key in mapping["columns"]:
                    flag(n, "missing", f"Missing {key}", key in ("marks", "attendance"))
            elif val != val.strip():
                flag(n, "whitespace", f"Remove surrounding spaces in {key}")
        names[r["student_id"]].add(r["name"])
        groups[r["student_id"], r["subject"], r["period"]].append(n)
        numeric = {}
        for key in ("marks", "maximum", "attendance"):
            if not r[key].strip():
                continue
            try:
                value = float(r[key])
            except ValueError:
                value = np.nan
            if not np.isfinite(value):
                flag(n, "type", f"{key} must be a finite number")
            elif key == "maximum" and value <= 0:
                flag(n, "invalid_marks", "Maximum must be positive")
            elif key == "attendance" and not 0 <= value <= 100:
                flag(n, "invalid_attendance", "Attendance must be 0–100")
            elif key == "marks" and value < 0:
                flag(n, "invalid_marks", "Marks cannot be negative")
            else:
                numeric[key] = value
        if numeric.get("marks", 0) > numeric.get("maximum", np.inf):
            flag(n, "invalid_marks", "Marks exceed maximum")

    if active:
        duplicate = pd.DataFrame.from_dict(raw, orient="index").duplicated()
        for n, repeated in duplicate.items():
            if repeated and n not in plan.edits:
                flag(n, "exact_duplicates", "Exact source duplicate. Compare before excluding.", True)
    for members in groups.values():
        if len(members) > 1:
            same = len({tuple(active[n].values()) for n in members}) == 1
            for n in members:
                flag(n, "duplicate_key" if same else "conflicts",
                     ("Repeated result" if same else "Conflicting result") +
                     f" (rows {', '.join(map(str, members[:8]))}). Keep one verified result or correct the key.")
    for n, r in active.items():
        sid = r["student_id"]
        if len(names[sid]) > 1 or existing.get(sid, r["name"]) != r["name"]:
            flag(n, "identity", "Different names for one ID. Check ID and name against earlier versions.")
        if not rows[n-1]["errors"]:
            group = (r["department"], r["class"], r["subject"], r["period"])
            if r["marks"].strip():
                scores[group, "marks"].append((n, float(r["marks"])/float(r["maximum"])*100))
            if r["attendance"].strip():
                scores[group, "attendance"].append((n, float(r["attendance"])))
    for (_, field), pairs in scores.items():
        if len(pairs) < 4:
            continue
        lo, hi = np.percentile([v for _, v in pairs], [25, 75])
        margin = 1.5 * (hi - lo)
        for n, value in pairs:
            if not lo - margin <= value <= hi + margin:
                flag(n, "outliers", f"Possible {field} IQR outlier. Retain if accurate.", True)

    changes = {row["row"]: row["proposed"] for row in rows if row["proposed"] != row["original"]}
    digest = json.dumps([repo.dataset_id, mapping["sha256"], changes, sorted(skip)], sort_keys=True)
    return dict(rows=rows, counts=dict(counts), retained=len(active),
                blocked=sum(bool(row["errors"]) for row in rows),
                token=hashlib.sha256(digest.encode()).hexdigest())
