# Roadmap

Phases in critical-path order: each one needs the one before it. Every task
is a GitHub Issue small enough to finish in one fresh session, with its
acceptance criteria and the tests that prove it.

| Phase | Goal | Issues |
|---|---|---|
| 1. Data connection | The app reads the team's database, locally and on Community Cloud | #8 (done), #9 |
| 2. Data layer | Every metric in the spec has a tested function in `dashboard/metrics.py` | #15–#29 |
| 3. Views | Each stakeholder question has a screen section that answers it, built as `design.md` draws it | #30–#35, #81, #84, #86 |
| 4. Filters | The interactions the spec lists work, and the numbers still reconcile | #36–#38, #83 |
| 5. Polish and deploy | The app follows every rule in `design.md`; `mockup.py` is gone; the live app link is in the README | #39, #40, #80, #82, #85, #87, #88 |
| 6. Make it yours | The team makes the dashboard its own, starting from a cover page; every test still passes. | #41 |

## Critical path

Each Issue waits for the ones it depends on to merge. Issue numbers below.

- **Phase 1:** #8 (done) → #9 → #15 (nothing in Phase 2 starts before the connection is solid).
- **#15 (spend tiles) unlocks most of the data layer:** #16, #17, #18, #19, #22, #27 and #29 all depend on it.
- **Data layer chains:** #19 → #20, #21 (suppliers); #22 → #23, #24 (contract vs. spot); #18 → #25 → #26 (customer prices); #27 → #28 (bridge and limits).
- **Views need their data:** #30 (Screen 1) ← #15, #16; #31 (Screen 2) ← #17, #18; #32 (Screen 3) ← #19, #20, #21; #33 (Screen 4) ← #22, #23, #24; #34 (Screen 5) ← #25, #26; #35 (Screen 6) ← #27, #28.
- **Filters need the screens:** #36 ← #30, #32, #33, #35; #37 ← #31, #34; #38 ← #29, #36.
- **Finish:** #39 (style pass) ← #36, #37, #38 → #40 (delete `mockup.py`, final deploy) → #41 (Make it yours).
- **Longest chain:** #9 → #15 → #19 → #20 → #32 → #36 → #38 → #39 → #40 → #41. Slipping any Issue on it moves the finish date.

---

## Dashboard review

When the dashboard is finished, a Pitch Lead (or the Pitch Lead side-quest holder) runs the final review. Each fix
becomes a GitHub Issue labeled `phase-1` through `phase-6`, for the phase it
belongs to, and each review adds one line below.

- 2026-12-08: fixes in #80, #81, #82, #83, #84, #85, #86, #87, #88
