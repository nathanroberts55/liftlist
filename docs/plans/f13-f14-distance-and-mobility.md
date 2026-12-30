# Distance units & mobility tracking — progress tracker

Tracks the three-release plan for distance entry/units (F-13) and completion/mobility tracking (F-14).
Update this file as work lands. `gh` CLI is authenticated as `nathanroberts55` (via Windows Credential Manager). Pass PR bodies with `--body-file` on PowerShell.

## Status

| Step | Scope | Branch | Commits | State |
|---|---|---|---|---|
| 1 | Decimal distance entry (`2.48 mi`), one-exercise session default on both builders (F-06/F-13) | `fix/distance-entry` | `16c7fcc` | Pushed; PR [#4](https://github.com/nathanroberts55/liftlist/pull/4) into `main` open; GitHub Actions `checks` stuck in `queued` (local ruff/pytest green) |
| 2 | Per-exercise distance units (mi/yd/m), canonical metres, `DISTANCE` replaces `WEIGHT_DISTANCE` (F-13), ADR 0008 | `feat/distance-units` (stacked on Step 1) | `464c463` + `662a433` (owner TLS) + `8d131e1` (ADR 0008) | Pushed (`8d131e1`); PR into `main` after PR #4 merges |
| — | Owner's origin TLS / cert-manager change (ADR 0007) | `feat/distance-units` | `662a433` | Committed on top of Step 2 by owner, pushed |
| 3 | `COMPLETION` ("Mark done") tracking, Mobility muscle group, 10 seeded mobility exercises, mark-all-sets-done, 0s rest default (F-14), ADR 0009 | `feat/mobility-tracking` (stacked on Step 2 at `8d131e1`) | committed locally (see branch tip) | Code, migrations, seed, tests, ADR 0009, and docs complete; local ruff/pytest green; PR into `main` after Step 2 merges |

## Decisions locked in

- Distance units: `MI`, `YD`, `M` only (no feet). Canonical storage metres `Decimal(12,4)`; `1 mi = 1609.344 m`, `1 yd = 0.9144 m`.
- Unit default lives on `Exercise.default_distance_unit`; overridden per `PlanItem` / `SessionItem` and snapshotted onto `PlanItem.distance_unit` and `SessionExercise.distance_unit` (and `SessionExercise.target_distance_m`). History never re-reads exercise defaults.
- `CARDIO`: duration and/or distance, at least one required.
- `DISTANCE` set fields: distance, steps (`reps` column, label "Steps (each way)"), optional weight, difficulty. No duration. Requires distance or steps. Plan target: sets + optional target distance.
- ADR numbering: ADR 0007 is the owner's origin-TLS change. Step 2's canonical-metre decision is **ADR 0008** (`docs/decisions/0008-canonical-metres-and-distance-units.md`), and Step 3's `COMPLETION` design is **ADR 0009** (`docs/decisions/0009-completion-tracking-and-mobility.md`).
- Release process: three sequential PRs into `main`, each merged with a merge commit once CI (`ruff` + `pytest`) passes. Note on 2026-12-30: GitHub-hosted `ubuntu-latest` jobs queued for >20 min without runner assignment (including fresh push runs); local `ruff check .`, `ruff format --check .`, and `pytest` (549 passed) all pass.
- Step 3 requirements (implemented):
  - `COMPLETION` = user-facing label "Mark done". Set fields: none beyond optional difficulty (1–10). Targets: `target_sets` only.
  - Rest defaults to 0 for `COMPLETION` items (Plan Items, session items, retro items, runner add-exercise) when rest is blank; explicit non-zero rest is kept.
  - Runner set screen for `COMPLETION`: **Mark done** logs the current set; **Mark all sets done** completes all remaining unlogged planned sets up to `target_sets` (difficulty omitted, skipped sets untouched, idempotent).
  - Mobility is the 13th `MuscleGroup` (`slug="mobility"`, `display_order=13`) created by data migration `0005`; 10 mobility exercises in `seed/exercises.json` (`primary = Mobility`, `tracking_type = COMPLETION`, 96 → 106 global exercises).
  - Mobility sets count in session set totals, summary muscle sets, and weekly volume (sets, under Mobility) but contribute 0 to tonnage. `COMPLETION` gets no PRs, increase flags, or weight charts.

## Step 3 checklist

- [x] Branch `feat/mobility-tracking`
- [x] ADR 0008 (distance units / canonical metres) and ADR 0009 (completion tracking & mobility)
- [x] `TrackingType.COMPLETION` + migrations (`0004` alter choices, `0005` Mobility muscle group) + 10 mobility exercises in `seed/exercises.json` via `seed_exercises`
- [x] `clean_item_targets` for `COMPLETION` (sets only, rest default 0); forms (`PlanItemForm`, `SessionItemForm`, `ExerciseForm`); runner `add_exercise`
- [x] `validate_set_fields` `COMPLETION` branch (difficulty only) and `SetLog.display_value`, `target_summary`, `goal_label`, progression prefill/last-time
- [x] `runner.mark_all_sets_done` service + view (`session_mark_all_done`) + URL + template button + tests
- [x] Templates: `_set_form.html`, `_set_fields.html` (already COMPLETION-safe), `_session_item_row.html`, `plans/item_form.html`, `exercises/form.html` (already COMPLETION-safe), `exercises/detail.html` (Mark done PR note), `_rest.html` preview label
- [x] Seed JSON + `seed_exercises` verified locally (`10 created, 96 unchanged`) and via tests
- [x] Tests updated (12 → 13 muscle groups, seed count 96 → 106) and added (`tests/test_completion_tracking.py`: services, forms, summary/stats, views, auth/isolation, volume vs tonnage)
- [x] Docs: PRD, TECH_SPEC, DESIGN, CHANGELOG, ADR 0009
- [x] `ruff check .`, `ruff format --check .`, `pytest` all green locally; committed on `feat/mobility-tracking`
- [ ] PRs merged in order: #4 (Step 1) → Step 2 PR → Step 3 PR into `main`
