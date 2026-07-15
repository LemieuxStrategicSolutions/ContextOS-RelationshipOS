---
id: jordan-example
name: Jordan Example
tier: 2                       # 1 closest .. 5 loosest — a promise about frequency, not affection
relationship: Former colleague; now runs ops at a mid-size manufacturer.
last_contact: 2030-05-02
cadence_days: null            # null = use the tier default (1:14 2:30 3:90 4:180 5:365)
birthday: 03-14               # MM-DD, or omit
promises:
  - what: Send the capacity-planning template we talked about.
    made_on: 2030-05-02
    due: 2030-05-16
    direction: i_owe_them     # i_owe_them | they_owe_me
    status: open              # open | kept | released
  - what: Intro to their former CFO.
    made_on: 2030-03-11
    due: 2030-03-20
    direction: they_owe_me
    status: kept
    kept_on: 2030-03-19
context: |
  Prefers a short written note over a call. Do not pitch — they refer unprompted when the
  fit is obvious.
---

# Jordan Example

Everything above is machine-checkable. Everything below is for you: what actually matters
about this person, in your own words, for the version of you who has forgotten.
