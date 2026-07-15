from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Optional, Sequence

from .people import (
    ERROR,
    WARNING,
    Issue,
    check_due,
    load_people,
    upcoming_birthdays,
    validate_people,
)
from .schema import SchemaValidator, load_schema

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _schema_path() -> Path:
    candidates = (
        PROJECT_ROOT / "schema" / "person.schema.json",
        Path(sys.prefix) / "share" / "contextos-relationshipos" / "person.schema.json",
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _iso_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected YYYY-MM-DD") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="relationshipos")
    parser.add_argument("--schema", type=Path, default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="validate every relationship record")
    validate.add_argument("path", type=Path)

    due = sub.add_parser("due", help="what is slipping: promises and cadences")
    due.add_argument("path", type=Path)
    due.add_argument("--as-of", type=_iso_date, default=dt.date.today())
    due.add_argument("--horizon", type=int, default=14, help="days ahead to surface upcoming promises")
    due.add_argument("--birthdays", type=int, default=30, help="days ahead to surface birthdays")
    due.add_argument("--tier", type=int, default=None, help="only this tier")
    due.add_argument("--json", dest="json_path", type=Path, default=None)
    due.add_argument("--strict", action="store_true")
    due.add_argument("--expect-findings", action="store_true")

    listing = sub.add_parser("list", help="print the roster")
    listing.add_argument("path", type=Path)
    listing.add_argument("--tier", type=int, default=None)
    return parser


def _report(issues, label) -> int:
    if issues:
        for issue in issues:
            print(issue.render(), file=sys.stderr)
        print(f"{label} failed: {len(issues)} issue(s)", file=sys.stderr)
        return 1
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if not args.path.is_dir():
            print(f"{args.command}: not a directory: {args.path}", file=sys.stderr)
            return 2
        validator = SchemaValidator(load_schema(args.schema or _schema_path()))
        people, issues = load_people(args.path)
        issues = list(issues) + validate_people(people, validator)

        if args.command == "validate":
            if _report(sorted(issues, key=lambda i: i.render()), "validation"):
                return 1
            print(f"validation passed: {len(people)} relationship record(s)")
            return 0

        if issues:
            return _report(sorted(issues, key=lambda i: i.render()), "validation (fix the records first)")

        if args.command == "list":
            rows = [p for p in people if args.tier in (None, p.tier)]
            width = max((len(p.name) for p in rows), default=4)
            for person in sorted(rows, key=lambda p: (p.tier or 9, p.name)):
                openp = sum(1 for x in person.promises if x.get("status") == "open")
                print(f"tier {person.tier}  {person.name:<{width}}  last {person.data.get('last_contact')}  "
                      f"cadence {person.cadence}d  open promises: {openp}")
            print(f"\n{len(rows)} relationship(s)")
            return 0

        selected = [p for p in people if args.tier in (None, p.tier)]
        findings = check_due(selected, args.as_of, args.horizon)
        findings += upcoming_birthdays(selected, args.as_of, args.birthdays)
    except (OSError, ValueError) as exc:
        print(f"{args.command}: {exc}", file=sys.stderr)
        return 2

    for finding in findings:
        stream = sys.stderr if finding.severity == ERROR else sys.stdout
        print(finding.render(), file=stream)

    if args.json_path is not None:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(json.dumps([f.to_dict() for f in findings], indent=2) + "\n", encoding="utf-8")

    counts = Counter(f.severity for f in findings)
    errors, warnings = counts[ERROR], counts[WARNING]
    summary = f"{len(selected)} relationship(s): {errors} needing action, {warnings} to watch, as of {args.as_of}"

    if args.expect_findings:
        print(summary)
        if not findings:
            print("expected findings in this fixture, found none", file=sys.stderr)
            return 1
        return 0
    if errors or (args.strict and warnings):
        print(summary, file=sys.stderr)
        return 1
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
