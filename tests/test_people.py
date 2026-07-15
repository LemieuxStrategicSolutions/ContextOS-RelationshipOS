from __future__ import annotations

import datetime as dt
import tempfile
import unittest
from pathlib import Path

import yaml

from contextos_relationshipos.cli import main
from contextos_relationshipos.people import (
    ERROR,
    WARNING,
    check_due,
    load_people,
    upcoming_birthdays,
    validate_people,
)
from contextos_relationshipos.schema import SchemaValidator, load_schema

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
VALIDATOR = SchemaValidator(load_schema(ROOT / "schema" / "person.schema.json"))
NOW = dt.date(2030, 6, 1)

BASE = {"id": "jane-doe", "name": "Jane Doe", "tier": 2, "last_contact": "2030-05-25"}


def write_person(data, body="# x\n") -> Path:
    root = Path(tempfile.mkdtemp())
    (root / "people").mkdir()
    path = root / "people" / f"{data['id']}.md"
    path.write_text("---\n" + yaml.safe_dump(data, sort_keys=False) + "---\n\n" + body, encoding="utf-8")
    return root


def loaded(data):
    people, issues = load_people(write_person(data))
    assert issues == [], issues
    return people


def msgs(items):
    return " ".join(getattr(i, "message", "") for i in items)


class RecordTests(unittest.TestCase):
    def test_valid_record_passes(self):
        self.assertEqual([], validate_people(loaded(dict(BASE)), VALIDATOR))

    def test_id_must_match_filename(self):
        people = loaded(dict(BASE))
        people[0].data["id"] = "someone-else"
        self.assertIn("must match the filename", msgs(validate_people(people, VALIDATOR)))

    def test_bad_last_contact_is_rejected(self):
        d = dict(BASE); d["last_contact"] = "recently"
        self.assertIn("must be a YYYY-MM-DD date", msgs(validate_people(loaded(d), VALIDATOR)))

    def test_unknown_tier_is_rejected(self):
        d = dict(BASE); d["tier"] = 9
        self.assertIn("must be one of", msgs(validate_people(loaded(d), VALIDATOR)))

    def test_unknown_field_is_rejected(self):
        d = dict(BASE); d["vibes"] = "good"
        self.assertIn("not an allowed property", msgs(validate_people(loaded(d), VALIDATOR)))

    def test_kept_promise_must_say_when(self):
        d = dict(BASE); d["promises"] = [
            {"what": "x", "made_on": "2030-01-01", "direction": "i_owe_them", "status": "kept"}
        ]
        self.assertIn("must say when it was kept", msgs(validate_people(loaded(d), VALIDATOR)))

    def test_only_a_kept_promise_carries_kept_on(self):
        d = dict(BASE); d["promises"] = [
            {"what": "x", "made_on": "2030-01-01", "direction": "i_owe_them", "status": "open",
             "kept_on": "2030-02-02"}
        ]
        self.assertIn("only a kept promise carries kept_on", msgs(validate_people(loaded(d), VALIDATOR)))

    def test_unknown_direction_is_rejected(self):
        d = dict(BASE); d["promises"] = [
            {"what": "x", "made_on": "2030-01-01", "direction": "vibes", "status": "open"}
        ]
        self.assertIn("must be one of", msgs(validate_people(loaded(d), VALIDATOR)))


class CadenceTests(unittest.TestCase):
    def test_contact_within_cadence_is_quiet(self):
        self.assertEqual([], check_due(loaded(dict(BASE)), NOW))

    def test_close_tier_overdue_is_an_action(self):
        d = dict(BASE); d["tier"] = 1; d["last_contact"] = "2030-01-01"
        found = check_due(loaded(d), NOW)
        self.assertEqual(ERROR, found[0].severity)
        self.assertIn("past a 14d cadence", msgs(found))

    def test_loose_tier_overdue_is_only_a_watch_item(self):
        d = dict(BASE); d["tier"] = 4; d["last_contact"] = "2029-01-01"
        self.assertEqual(WARNING, check_due(loaded(d), NOW)[0].severity)

    def test_explicit_cadence_overrides_the_tier_default(self):
        d = dict(BASE); d["tier"] = 5; d["cadence_days"] = 7; d["last_contact"] = "2030-05-01"
        self.assertIn("past a 7d cadence", msgs(check_due(loaded(d), NOW)))


class PromiseTests(unittest.TestCase):
    def _with(self, promise):
        d = dict(BASE); d["promises"] = [promise]; return loaded(d)

    def test_promise_i_owe_past_due_is_an_action(self):
        found = check_due(self._with(
            {"what": "send it", "made_on": "2030-04-01", "due": "2030-04-10",
             "direction": "i_owe_them", "status": "open"}), NOW)
        self.assertEqual(ERROR, found[0].severity)
        self.assertIn("you owe", msgs(found))

    def test_promise_they_owe_past_due_is_only_a_watch_item(self):
        found = check_due(self._with(
            {"what": "send it", "made_on": "2030-04-01", "due": "2030-04-10",
             "direction": "they_owe_me", "status": "open"}), NOW)
        self.assertEqual(WARNING, found[0].severity)
        self.assertIn("they owe you", msgs(found))

    def test_promise_due_inside_the_horizon_is_surfaced_early(self):
        found = check_due(self._with(
            {"what": "send it", "made_on": "2030-05-01", "due": "2030-06-10",
             "direction": "i_owe_them", "status": "open"}), NOW)
        self.assertIn("promise-due-soon", found[0].check)

    def test_promise_beyond_the_horizon_is_quiet(self):
        self.assertEqual([], check_due(self._with(
            {"what": "send it", "made_on": "2030-05-01", "due": "2030-09-01",
             "direction": "i_owe_them", "status": "open"}), NOW))

    def test_old_undated_promise_i_owe_is_surfaced(self):
        found = check_due(self._with(
            {"what": "look at it", "made_on": "2030-01-01", "direction": "i_owe_them", "status": "open"}), NOW)
        self.assertIn("nothing will ever surface it", msgs(found))

    def test_kept_promise_is_never_surfaced(self):
        self.assertEqual([], check_due(self._with(
            {"what": "send it", "made_on": "2030-01-01", "due": "2030-01-02",
             "direction": "i_owe_them", "status": "kept", "kept_on": "2030-01-02"}), NOW))

    def test_released_promise_is_never_surfaced(self):
        self.assertEqual([], check_due(self._with(
            {"what": "send it", "made_on": "2030-01-01", "due": "2030-01-02",
             "direction": "i_owe_them", "status": "released"}), NOW))


class BirthdayTests(unittest.TestCase):
    def test_upcoming_birthday_is_surfaced(self):
        d = dict(BASE); d["birthday"] = "06-14"
        self.assertIn("birthday is 2030-06-14", msgs(upcoming_birthdays(loaded(d), NOW, 30)))

    def test_distant_birthday_is_quiet(self):
        d = dict(BASE); d["birthday"] = "11-30"
        self.assertEqual([], upcoming_birthdays(loaded(d), NOW, 30))

    def test_birthday_just_past_rolls_to_next_year_and_stays_quiet(self):
        d = dict(BASE); d["birthday"] = "05-30"
        self.assertEqual([], upcoming_birthdays(loaded(d), NOW, 30))

    def test_absent_birthday_is_fine(self):
        self.assertEqual([], upcoming_birthdays(loaded(dict(BASE)), NOW, 30))


class ExampleTests(unittest.TestCase):
    def test_examples_validate(self):
        people, issues = load_people(EXAMPLES)
        self.assertEqual([], issues)
        self.assertEqual([], validate_people(people, VALIDATOR))
        self.assertEqual(5, len(people))

    def test_fixture_exercises_every_check(self):
        people, _ = load_people(EXAMPLES)
        checks = {f.check for f in check_due(people, NOW)} | {f.check for f in upcoming_birthdays(people, NOW, 30)}
        expected = {"cadence-overdue", "promise-overdue", "promise-due-soon", "promise-undated", "birthday"}
        self.assertEqual(expected, checks, f"missing: {expected - checks}")

    def test_cli_validate_exits_zero(self):
        self.assertEqual(0, main(["validate", str(EXAMPLES)]))

    def test_cli_due_exits_nonzero_when_something_is_owed(self):
        self.assertEqual(1, main(["due", str(EXAMPLES), "--as-of", "2030-06-01"]))


if __name__ == "__main__":
    unittest.main()
