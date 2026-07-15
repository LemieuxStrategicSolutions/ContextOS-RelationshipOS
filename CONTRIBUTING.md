# Contributing

Two things this project will not do, no matter how often they're requested:

1. **Score, rank, or rate people.** Tiers are a promise you make about frequency, not a
   judgment about worth. Nothing here decides who "matters more."
2. **Infer sentiment.** No check may guess how a relationship is going. Every finding is a
   record, a date, and a number.

## Development

```sh
python3 -m venv .venv && source .venv/bin/activate && python -m pip install -e .
PYTHONPATH=src python -m unittest discover -s tests -v
relationshipos due examples --as-of 2030-06-01
```

## Pull requests

- A new check needs positive AND negative tests, a README row, and a seeded case in
  `examples/` — the fixture is expected to exercise every check.
- Preserve the severity ethic: what YOU owe is an action item; what someone owes you is a
  watch item. Chasing is the user's call.
- Everyone in `examples/` is invented. Never include a real person, contact detail,
  employer, client, or private note.
