# Distance units & mobility tracking — progress tracker

Tracks the three-release plan for distance entry/units (F-13) and completion/mobility tracking (F-14).
Update this file as work lands. `gh` CLI is authenticated as `nathanroberts55`. Pass PR bodies with `--body-file` on PowerShell.

## Status

| Step | Scope | Branch | Commits / merge | State |
|---|---|---|---|---|
| 1 | Decimal distance entry (`2.48 mi`), one-exercise session default on both builders (F-06/F-13) | `fix/distance-entry` | `16c7fcc` (merge `a0813ee`) | **Merged** into `main` via PR [#4](https://github.com/nathanroberts55/liftlist/pull/4) |
| 2 | Per-exercise distance units (mi/yd/m), canonical metres, `DISTANCE` replaces `WEIGHT_DISTANCE` (F-13), ADR 0008 | `feat/distance-units` | `464c463` + `8d131e1` (merge `a72d6bf`, plus `fcf9432` tracker) | **Merged** into `main` via PR [#5](https://github.com/nathanroberts55/liftlist/pull/5); local ruff + 523 tests green on merged tree |
| — | Owner's origin TLS / cert-manager change (ADR 0007) | `feat/distance-units` | `662a433` | Included in `main` via PR #5 (preserved, not force-pushed) |
| 3 | `COMPLETION` ("Mark done") tracking, Mobility muscle group, 10 seeded mobility exercises, mark-all-sets-done, 0s rest default (F-14), ADR 0009 | `feat/mobility-tracking` | `5333247` | **PR [#6](https://github.com/nathanroberts55/liftlist/pull/6)** open into main; local ruff + 549 tests green on merged tree |

## Decisions locked in

- Distance units: `MI`, `YD`, `M` only (no feet). Canonical storage metres `Decimal(12,4)`; `1 mi = 1609.344 m`, `1 yd = 0.9144 m`.
- Unit default lives on `Exercise.default_distance_unit`; overridden per `PlanItem` / session item and snapshotted onto `PlanItem.distance_unit` and `SessionExercise.distance_unit` (and `SessionExercise.target_distance_m`). History never re-reads exercise defaults.
- `CARDIO`: duration and/or distance, at least one required.
- `DISTANCE` set fields: distance, steps (`reps` column, label "Steps (each way)"), optional weight, difficulty. No duration. Requires distance or steps. Plan target: sets + optional target distance.
- ADR numbering: ADR 0007 is the owner's origin-TLS change. Step 2's canonical-metre decision is **ADR 0008** (`docs/decisions/0008-canonical-metres-and-distance-units.md`), and Step 3's `COMPLETION` design is **ADR 0009** (`docs/decisions/0009-completion-tracking-and-mobility.md`).
- Release process note (2026-12-30): three sequential PRs into `main`, each merged with a merge commit. GitHub-hosted `ubuntu-latest` jobs stayed stuck in `queued` with no runner assigned (>20 min, including fresh push runs) and were cancelled by the owner. With owner approval, PRs were merged on local green gates (`ruff check .`, `ruff format --check .`, `pytest`) verified on each merge result (verified tree-equal to `origin/main` after each merge). Queued CI and Docker publish runs spawned by these merges were cancelled so jobs don't pile up or publish `:latest` out of order once runners recover — **re-run `Publish Docker image` on the final `main` HEAD once GitHub-hosted runners recover**.

## Step 3 checklist

- [x] Branch `feat/mobility-tracking`
- [x] ADR 0008 (distance units / canonical metres) and ADR 0009 (completion tracking & mobility)
- [x] `TrackingType.COMPLETION` + migrations (`0004` alter choices, `0005` Mobility muscle group) + 10 mobility exercises in `seed/exercises.json` via `seed_exercises`
- [x] `clean_item_targets` for `COMPLETION` (sets only, rest default 0); forms (`PlanItemForm`, `SessionItemForm`); runner `add_exercise`
- [x] `validate_set_fields` `COMPLETION` branch (difficulty only) and `SetLog.display_value`, progression prefill/last-time
- [x] `runner.mark_all_sets_done` service + view (`session_mark_all_done`) + URL + template button + tests
- [x] Templates: `_set_form.html`, `_session_item_row.html`, `plans/item_form.html`, `exercises/detail.html` (Mark done PR note), `_rest.html` preview label
- [x] Seed JSON + `seed_exercises` verified locally (`10 created, 96 unchanged`) and via tests
- [x] Tests updated (12 → 13 muscle groups, seed count 96 → 106) and added (`tests/test_completion_tracking.py`: services, forms, summary/stats, views, auth/isolation, volume vs tonnage)
- [x] Docs: PRD, TECH_SPEC, DESIGN, CHANGELOG, ADR 0009
- [x] Local index rebuilt cleanly after stale `cache-tree` corruption (tree verified equal to `ls-files` before commit `5333247`)
- [x] PRs merged in order into `main`: #4 (Step 1) → #5 (Step 2) → Step 3 PR
