#!/usr/bin/env python3
"""Validate the Auto-Like After Positive Reply benchmark dataset.

Usage:
    python3 examples/validate.py [path/to/edge-cases.json]

Checks that the file is valid JSON, that the metadata and every case contain
the required fields, that category and guardrail labels are valid, and that the
decision invariants hold. Prints a summary table of case counts by category.

Exit codes:
    0  the dataset is valid
    1  one or more validation errors were found
    2  the file could not be read

Zero dependencies; requires Python 3.8 or newer.
"""

import json
import sys
from collections import Counter
from pathlib import Path

DEFAULT_DATASET = Path(__file__).resolve().parent / "edge-cases.json"

POSITIVE_CATEGORIES = (
    "gratitude",
    "encouragement",
    "celebration",
    "shared_humor",
    "constructive_enthusiasm",
)
GUARDRAILS = (
    "sarcasm",
    "condolence_or_grief",
    "neutral_question",
    "polite_disagreement",
    "spam_or_self_promo",
    "ambiguous_low_confidence",
)
VALID_CATEGORIES = POSITIVE_CATEGORIES + GUARDRAILS

REQUIRED_METADATA = ("schema_version", "threshold", "description", "cases")
REQUIRED_CASE_FIELDS = (
    "id",
    "parent_post_context",
    "comment",
    "expected_should_like",
    "category",
    "guardrail",
    "min_confidence",
    "rationale",
)
TEXT_CASE_FIELDS = ("id", "parent_post_context", "comment", "rationale")

MIN_CASES_PER_CATEGORY = 3
THRESHOLD_FLOOR = 0.75


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_metadata(data, errors):
    for field in REQUIRED_METADATA:
        if field not in data:
            errors.append(f"metadata: missing required field '{field}'")

    if "schema_version" in data and not (
        isinstance(data["schema_version"], str) and data["schema_version"].strip()
    ):
        errors.append("metadata: 'schema_version' must be a non-empty string")

    if "description" in data and not (
        isinstance(data["description"], str) and data["description"].strip()
    ):
        errors.append("metadata: 'description' must be a non-empty string")

    if "threshold" in data:
        threshold = data["threshold"]
        if not is_number(threshold) or not (THRESHOLD_FLOOR <= threshold <= 1.0):
            errors.append(
                f"metadata: 'threshold' must be a number between {THRESHOLD_FLOOR} and 1.0"
            )

    categories = data.get("categories")
    if categories is not None:
        if not isinstance(categories, dict):
            errors.append("metadata: 'categories' must be an object")
        else:
            if list(categories.get("positive", [])) != list(POSITIVE_CATEGORIES) and set(
                categories.get("positive", [])
            ) != set(POSITIVE_CATEGORIES):
                errors.append("metadata: 'categories.positive' does not match the specification")
            if set(categories.get("guardrails", [])) != set(GUARDRAILS):
                errors.append("metadata: 'categories.guardrails' does not match the specification")


def validate_case(index, case, seen_ids, errors):
    label = f"case #{index + 1}"
    if not isinstance(case, dict):
        errors.append(f"{label}: must be a JSON object")
        return

    case_id = case.get("id")
    if isinstance(case_id, str) and case_id.strip():
        label = f"case '{case_id}'"

    missing = [field for field in REQUIRED_CASE_FIELDS if field not in case]
    if missing:
        errors.append(f"{label}: missing required field(s): {', '.join(missing)}")
        return

    for field in TEXT_CASE_FIELDS:
        value = case[field]
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{label}: '{field}' must be a non-empty string")

    if isinstance(case_id, str):
        if case_id in seen_ids:
            errors.append(f"{label}: duplicate id")
        seen_ids.add(case_id)

    should_like = case["expected_should_like"]
    if not isinstance(should_like, bool):
        errors.append(f"{label}: 'expected_should_like' must be true or false")
        return

    category = case["category"]
    guardrail = case["guardrail"]
    min_confidence = case["min_confidence"]

    if category not in VALID_CATEGORIES:
        errors.append(f"{label}: invalid category '{category}'")

    if guardrail is not None and guardrail not in GUARDRAILS:
        errors.append(f"{label}: invalid guardrail '{guardrail}'")

    if min_confidence is not None and not (
        is_number(min_confidence) and 0.0 <= min_confidence <= 1.0
    ):
        errors.append(f"{label}: 'min_confidence' must be a number between 0 and 1, or null")

    if should_like:
        # Invariant: an auto-like requires a positive category and no guardrail.
        if guardrail is not None:
            errors.append(
                f"{label}: expected_should_like is true but guardrail is '{guardrail}' (must be null)"
            )
        if category not in POSITIVE_CATEGORIES:
            errors.append(
                f"{label}: expected_should_like is true but category '{category}' is not a positive category"
            )
    else:
        # Invariant: a no-action decision must be explained by a guardrail
        # or by an ambiguous / low-confidence reason.
        ambiguous_reason = (
            category == "ambiguous_low_confidence"
            or guardrail == "ambiguous_low_confidence"
        )
        if guardrail is None and not ambiguous_reason:
            errors.append(
                f"{label}: expected_should_like is false but no guardrail or ambiguous reason is given"
            )
        if guardrail is not None and category in POSITIVE_CATEGORIES:
            errors.append(
                f"{label}: guardrail '{guardrail}' is set but category '{category}' is a positive category"
            )


def print_summary(cases, threshold):
    counts = Counter(c.get("category") for c in cases if isinstance(c, dict))
    likes = Counter(
        c.get("category")
        for c in cases
        if isinstance(c, dict) and c.get("expected_should_like") is True
    )

    name_width = max(len(name) for name in VALID_CATEGORIES + ("TOTAL",))
    header = f"  {'Category':<{name_width}}  {'Group':<10}  {'Cases':>5}  {'Auto-Like':>9}  {'No Action':>9}"
    rule = "  " + "-" * (len(header) - 2)

    print()
    print("Auto-Like After Positive Reply benchmark summary")
    print(f"  Default threshold: {threshold}")
    print()
    print(header)
    print(rule)

    total = 0
    total_likes = 0
    for group, names in (("positive", POSITIVE_CATEGORIES), ("guardrail", GUARDRAILS)):
        group_total = 0
        group_likes = 0
        for name in names:
            count = counts.get(name, 0)
            like = likes.get(name, 0)
            group_total += count
            group_likes += like
            print(
                f"  {name:<{name_width}}  {group:<10}  {count:>5}  {like:>9}  {count - like:>9}"
            )
        print(
            f"  {'subtotal':<{name_width}}  {group:<10}  {group_total:>5}  {group_likes:>9}  {group_total - group_likes:>9}"
        )
        print(rule)
        total += group_total
        total_likes += group_likes

    unknown = sum(count for name, count in counts.items() if name not in VALID_CATEGORIES)
    if unknown:
        print(f"  {'(unknown category)':<{name_width}}  {'-':<10}  {unknown:>5}")
        total += unknown

    print(f"  {'TOTAL':<{name_width}}  {'':<10}  {total:>5}  {total_likes:>9}  {total - total_likes:>9}")
    print()
    return total, total_likes


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_DATASET

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"ERROR: cannot read {path}: {exc}", file=sys.stderr)
        return 2

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"ERROR: {path} is not valid JSON: {exc}", file=sys.stderr)
        return 1

    errors = []

    if not isinstance(data, dict):
        print("ERROR: top level of the dataset must be a JSON object", file=sys.stderr)
        return 1

    validate_metadata(data, errors)

    cases = data.get("cases")
    if not isinstance(cases, list):
        errors.append("metadata: 'cases' must be an array")
        cases = []
    elif not cases:
        errors.append("metadata: 'cases' must not be empty")

    seen_ids = set()
    for index, case in enumerate(cases):
        validate_case(index, case, seen_ids, errors)

    counts = Counter(c.get("category") for c in cases if isinstance(c, dict))
    for name in VALID_CATEGORIES:
        if counts.get(name, 0) < MIN_CASES_PER_CATEGORY:
            errors.append(
                f"coverage: category '{name}' has {counts.get(name, 0)} case(s); "
                f"at least {MIN_CASES_PER_CATEGORY} required"
            )

    total, total_likes = print_summary(cases, data.get("threshold", "n/a"))

    if errors:
        print(f"FAILED: {len(errors)} error(s) found in {path}")
        for error in errors:
            print(f"  - {error}")
        return 1

    print(
        f"PASSED: {total} cases validated, 0 errors "
        f"({total_likes} expected Auto-Like, {total - total_likes} expected No Action)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
