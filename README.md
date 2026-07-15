# ContextOS-RelationshipOS

[![CI](https://github.com/LemieuxStrategicSolutions/ContextOS-RelationshipOS/actions/workflows/ci.yml/badge.svg)](https://github.com/LemieuxStrategicSolutions/ContextOS-RelationshipOS/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**A CRM tracks what people are worth to you. This tracks what you owe them.**

ContextOS-RelationshipOS is the stewardship layer of the ContextOS ecosystem: plain Markdown records of the people you're accountable to, and a checker that surfaces the two things that decay silently — **a promise you made and didn't keep**, and **a person you meant to stay close to and drifted from**.

> **Alpha (v0.1):** deterministic records and checks. It reports only what it can prove from files on disk. No network, no model, no scoring of human beings.

## Why this and not a CRM

A pipeline looks fine right up until it doesn't, because the things that rot don't show up in it:

- *"I'll send you that template."* You meant it. It was five weeks ago. Nothing anywhere is going to remind you, and they've stopped expecting it.
- The person who's referred you work for years, who you last spoke to in March, who you'd swear you talked to recently.

Neither is a discipline problem. They're both **records problems**: you never wrote down the promise with a date, so nothing could ever surface it. This tool is that record, plus the check.

What it deliberately doesn't do: score, rank, rate, or infer sentiment. Tiers are a promise *you* make about frequency, not a judgment about worth, and nothing here decides how a relationship "feels."

## Five-minute demo

`examples/` is a small synthetic roster with the failure modes seeded on purpose:

```bash
relationshipos validate examples
relationshipos list     examples
relationshipos due      examples --as-of 2030-06-01
```

```text
jordan-example  [cadence-overdue/error]    tier 1: last contact 91d ago, 77d past a 14d cadence
jordan-example  [promise-overdue/error]    you owe: "Send the capacity-planning template" — 77d past due
alex-rivera     [promise-due-soon/warning] you owe: "Share the revised onboarding checklist" — due 2030-06-10
dana-cruz       [promise-overdue/warning]  they owe you: "Send the write-up from the offsite" — 50d past due
sam-okonkwo     [promise-undated/warning]  you owe: "Look at their deploy script" — made 203d ago with no
                                           due date, so nothing will ever surface it
sam-okonkwo     [cadence-overdue/warning]  tier 3: last contact 203d ago, 113d past a 90d cadence
jordan-example  [birthday/warning]         Jordan Example's birthday is 2030-06-14 (13d)
```

The `promise-undated` finding is the one worth staring at. *"Sure, I'll take a look sometime"* has no due date, so it never comes due, so it never gets kept — and the only trace is a person who slowly stops asking.

## The record

One Markdown file per person. Frontmatter is checkable; the prose below it is for you.

```yaml
---
id: jordan-example              # must match the filename
name: Jordan Example
tier: 1                         # 1 closest .. 5 loosest
relationship: Former colleague; runs ops at a mid-size manufacturer.
last_contact: 2030-03-02
cadence_days: null              # null = tier default (1:14 2:30 3:90 4:180 5:365)
birthday: 06-14                 # MM-DD, or omit
promises:
  - what: Send the capacity-planning template we talked about.
    made_on: 2030-03-02
    due: 2030-03-16
    direction: i_owe_them       # i_owe_them | they_owe_me
    status: open                # open | kept | released
context: |
  Prefers a short written note over a call. Refers unprompted when the fit is obvious.
---

# Jordan Example

Everything above is machine-checkable. Everything below is for you: what actually matters
about this person, in your own words, for the version of you who has forgotten.
```

`validate` enforces the parts that make the checks trustworthy: dates are real dates, the id matches the filename, a **kept promise says when it was kept** (a claim you can't check later isn't a record), and only a kept promise carries `kept_on`.

## The checks

| Check | Finds | Severity |
|---|---|---|
| `promise-overdue` | An open promise past its due date | **error** if you owe it, warning if they do |
| `promise-due-soon` | An open promise due inside the horizon (default 14d) | warning |
| `promise-undated` | A promise you owe, made 90+ days ago, with **no due date** — nothing will ever surface it | warning |
| `cadence-overdue` | Last contact older than the cadence | **error** at tier 1–2, warning below |
| `birthday` | A birthday inside the window (default 30d) | warning |

The severity split is the whole ethic: **what you owe is an action item; what someone owes you is a watch item.** Chasing people is your call, not the tool's.

`--tier 1` narrows to your closest relationships, `--strict` fails on warnings, `--json` hands findings to another tool. Exit is non-zero when something's owed, so it gates cleanly in a morning routine.

## Use it with ContextOS

```bash
relationshipos due ~/your-context-repo/people --as-of "$(date +%F)" --json due.json
```

Point it at a `people/` directory in your private context repo and run it in your morning loop. It composes with [ContextOS-DailyLoop](https://github.com/LemieuxStrategicSolutions/ContextOS-DailyLoop) (a capture mentioning a promise can update the record), [ContextOS-RoutineLedger](https://github.com/LemieuxStrategicSolutions/ContextOS-RoutineLedger) (register the check itself as a routine), and [ContextOS-ContextCheck](https://github.com/LemieuxStrategicSolutions/ContextOS-ContextCheck) (audit the records for drift). It requires none of them.

## Install

Python 3.9+ and PyYAML 6.x.

```bash
python3 -m venv .venv && source .venv/bin/activate && python -m pip install .
```

Start from [`templates/person.md`](templates/person.md).

## Privacy

**This is the most sensitive data in the ecosystem — keep your records in a private repo.** The CLI is local-first and offline: it reads the path you give it, makes no network calls, runs no model, and uploads nothing. Everyone in `examples/` is invented.

## License

MIT — see [`LICENSE`](LICENSE).
