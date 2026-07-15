"""Relationship records, and what's slipping.

A CRM tracks deals. This tracks **what you owe people** — a promise you made out loud,
a cadence you meant to keep — because those are what actually decay, silently, while the
pipeline looks fine.

Everything here is deterministic. A promise is overdue or it isn't; a contact is past its
cadence or it isn't. Nothing infers how a relationship "feels".
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import yaml

from .schema import SchemaValidator


PERSON_FILE_RE = re.compile(r"^[a-z0-9][a-z0-9-]*\.md$")

# Tier is how much of your attention a relationship has a claim on. It is not how much you
# like someone — it's a promise about frequency you're choosing to make, so it can be checked.
DEFAULT_CADENCE_DAYS = {1: 14, 2: 30, 3: 90, 4: 180, 5: 365}


@dataclass(frozen=True)
class Issue:
    path: Path
    location: str
    message: str

    def render(self) -> str:
        return f"{self.path}:{self.location}: {self.message}"


@dataclass(frozen=True)
class Finding:
    check: str
    severity: str
    person: str
    message: str

    def render(self) -> str:
        return f"{self.person}: [{self.check}/{self.severity}] {self.message}"

    def to_dict(self) -> Dict[str, str]:
        return {"check": self.check, "severity": self.severity, "person": self.person, "message": self.message}


ERROR = "error"
WARNING = "warning"


@dataclass
class Person:
    path: Path
    data: Dict[str, Any]
    body: str = ""

    @property
    def person_id(self) -> str:
        value = self.data.get("id")
        return value if isinstance(value, str) else ""

    @property
    def name(self) -> str:
        return str(self.data.get("name", self.person_id))

    @property
    def tier(self) -> Optional[int]:
        value = self.data.get("tier")
        return value if isinstance(value, int) else None

    @property
    def cadence(self) -> Optional[int]:
        explicit = self.data.get("cadence_days")
        if isinstance(explicit, int):
            return explicit
        return DEFAULT_CADENCE_DAYS.get(self.tier or 0)

    @property
    def promises(self) -> List[Dict[str, Any]]:
        return list(self.data.get("promises") or [])


def _normalize(value: Any) -> Any:
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()[:10]
    if isinstance(value, dict):
        return {str(k): _normalize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalize(v) for v in value]
    return value


def parse_date(value: Any) -> Optional[dt.date]:
    if isinstance(value, dt.date):
        return value
    if not isinstance(value, str):
        return None
    match = re.match(r"^(\d{4}-\d{2}-\d{2})", value.strip())
    if not match:
        return None
    try:
        return dt.date.fromisoformat(match.group(1))
    except ValueError:
        return None


def load_people(root: Path) -> Tuple[List[Person], List[Issue]]:
    people: List[Person] = []
    issues: List[Issue] = []
    directory = root / "people" if (root / "people").is_dir() else root

    for path in sorted(directory.rglob("*.md")):
        if not PERSON_FILE_RE.match(path.name):
            continue
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        if not lines or lines[0].strip() != "---":
            issues.append(Issue(path, "$", "missing YAML frontmatter"))
            continue
        try:
            closing = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
        except StopIteration:
            issues.append(Issue(path, "$", "frontmatter is not closed with ---"))
            continue
        try:
            data = yaml.safe_load("\n".join(lines[1:closing]))
        except yaml.YAMLError as exc:
            issues.append(Issue(path, "$", f"invalid YAML: {exc}"))
            continue
        if not isinstance(data, dict):
            issues.append(Issue(path, "$", "frontmatter must be a mapping"))
            continue
        people.append(Person(path=path, data=_normalize(data), body="\n".join(lines[closing + 1 :])))
    return people, issues


def validate_people(people: Sequence[Person], validator: SchemaValidator) -> List[Issue]:
    issues: List[Issue] = []
    seen: Dict[str, Person] = {}

    for person in people:
        for location, message in validator.validate(person.data):
            issues.append(Issue(person.path, location, message))
        pid = person.person_id
        if not pid:
            continue
        if pid in seen:
            issues.append(Issue(person.path, "$.id", f"duplicate person id, also in {seen[pid].path.name}"))
            continue
        seen[pid] = person

        if person.path.stem != pid:
            issues.append(Issue(person.path, "$.id", f"id must match the filename ({person.path.stem})"))

        if parse_date(person.data.get("last_contact")) is None:
            issues.append(Issue(person.path, "$.last_contact", "last_contact must be a YYYY-MM-DD date"))

        for index, promise in enumerate(person.promises):
            loc = f"$.promises[{index}]"
            if parse_date(promise.get("made_on")) is None:
                issues.append(Issue(person.path, f"{loc}.made_on", "made_on must be a YYYY-MM-DD date"))
            if promise.get("due") is not None and parse_date(promise.get("due")) is None:
                issues.append(Issue(person.path, f"{loc}.due", "due must be a YYYY-MM-DD date or null"))
            # A kept promise without a date is a claim you can't check later.
            if promise.get("status") == "kept" and not promise.get("kept_on"):
                issues.append(Issue(person.path, f"{loc}.kept_on", "a kept promise must say when it was kept"))
            if promise.get("status") != "kept" and promise.get("kept_on"):
                issues.append(Issue(person.path, f"{loc}.kept_on", "only a kept promise carries kept_on"))
    return issues


def check_due(people: Sequence[Person], as_of: dt.date, horizon_days: int = 14) -> List[Finding]:
    """What's slipping, and what's about to.

    Two things decay quietly: a promise you made and didn't keep, and a person you meant to
    stay close to and drifted from. Both are checkable facts, so neither should be a surprise.
    """

    findings: List[Finding] = []

    for person in people:
        pid = person.person_id or person.path.stem

        for promise in person.promises:
            if promise.get("status") != "open":
                continue
            what = str(promise.get("what", "")).strip()
            due = parse_date(promise.get("due"))
            made = parse_date(promise.get("made_on"))
            owed_by_me = promise.get("direction") == "i_owe_them"

            if due is not None and due < as_of:
                days = (as_of - due).days
                findings.append(
                    Finding("promise-overdue", ERROR if owed_by_me else WARNING, pid,
                            f"{'you owe' if owed_by_me else 'they owe you'}: \"{what}\" — {days}d past due ({due})")
                )
            elif due is not None and (due - as_of).days <= horizon_days:
                findings.append(
                    Finding("promise-due-soon", WARNING, pid,
                            f"{'you owe' if owed_by_me else 'they owe you'}: \"{what}\" — due {due}")
                )
            elif due is None and made is not None and (as_of - made).days > 90 and owed_by_me:
                # An undated promise never comes due, so it never gets kept. That's the
                # failure mode of "sure, I'll get you that sometime".
                findings.append(
                    Finding("promise-undated", WARNING, pid,
                            f"you owe: \"{what}\" — made {(as_of - made).days}d ago with no due date, "
                            "so nothing will ever surface it")
                )

        last = parse_date(person.data.get("last_contact"))
        cadence = person.cadence
        if last is None or cadence is None:
            continue
        overdue_by = (as_of - last).days - cadence
        if overdue_by > 0:
            severity = ERROR if (person.tier or 5) <= 2 else WARNING
            findings.append(
                Finding("cadence-overdue", severity, pid,
                        f"tier {person.tier}: last contact {(as_of - last).days}d ago, "
                        f"{overdue_by}d past a {cadence}d cadence")
            )

    return sorted(findings, key=lambda f: (f.person, f.check))


def upcoming_birthdays(people: Sequence[Person], as_of: dt.date, within_days: int = 30) -> List[Finding]:
    findings: List[Finding] = []
    for person in people:
        raw = person.data.get("birthday")
        if not isinstance(raw, str):
            continue
        match = re.search(r"(\d{2})-(\d{2})$", raw.strip())
        if not match:
            continue
        month, day = int(match.group(1)), int(match.group(2))
        for year in (as_of.year, as_of.year + 1):
            try:
                occasion = dt.date(year, month, day)
            except ValueError:
                continue
            delta = (occasion - as_of).days
            if 0 <= delta <= within_days:
                findings.append(
                    Finding("birthday", WARNING, person.person_id or person.path.stem,
                            f"{person.name}'s birthday is {occasion} ({delta}d)")
                )
                break
    return sorted(findings, key=lambda f: f.person)
