# Distance units & mobility tracking — progress tracker

Tracks the three-release plan for distance entry/units (F-13) and completion/mobility tracking (F-14).
Update this file as work lands. `gh` CLI is authenticated as `nathanroberts55`. Pass PR bodies with `--body-file` on PowerShell.

## Status

| Step | Scope | Branch | Commits | State |
|---|---|---|---|---|
| 1 | Decimal distance entry (`2.48 mi`), one-exercise session default on both builders (F-06/F-13) | `fix/distance-entry` | `16c7fcc` (merge `a0813ee`) | **Merged** into `main` via PR [#4](https://github.com/nathanroberts55/liftlist/pull/4); local ruff/pytest on merged `main` green |
| 2 | Per-exercise distance units (mi/yd/m), canonical metres, `DISTANCE` replaces `WEIGHT_DISTANCE` (F-13), ADR 0008 | `feat/distance-units` | `464c463` + `662a433` + `8d131e1` | Ready for PR into `main`; `main` merged in |
| - | Owner's origin TLS / cert-manager change (ADR 0007) | `feat/distance-units` | `662a433` | Committed on top of Step 2 by owner |
| 3 | `COMPLETION` ("Mark done") tracking, Mobility muscle group, seeded mobility exercises, mark-all-sets-done, 0s rest default (F-14), ADR 0009 | `feat/mobility-tracking` | `5333247` | Committed locally on `feat/mobility-tracking`; PR into `main` after Step 2 merges |

Note on CI (2026-12-30): GitHub-hosted `ubuntu-latest` jobs stayed stuck in `queued` with no runner assigned (>20 min) and were cancelled. With owner approval, PRs merge on local green gates (`ruff check .`, `ruff format --check .`, `pytest`) verified on each merge result. Queued CI and Docker publish runs spawned by pushes/merges are cancelled to avoid pile-ups and out-of-order image publishes; re-run Docker publish on `main` once GitHub runners recover.

## Decisions locked in

- Distance units: `MI`, `YD`, `M` only (no feet). Canonical storage metres `Decimal(12,4)`; `1 mi = 1609.344 m`, `1 yd = 0.9144 m`.
- Unit default lives on `Exercise.default_distance_unit`; overridden per `PlanItem` / `SessionItem` and snapshotted onto `PlanItem.distance_unit` and `SessionExercise.distance_unit` (and `SessionExercise.target_distance_m`). History never re-reads exercise defaults.
- `CARDIO`: duration and/or distance, at least one required.
- `DISTANCE` set fields: distance, steps (`reps` column, label "Steps (each way)"), optional weight, difficulty. No duration. Requires distance or steps. Plan target: sets + optional target distance.
- ADR numbering: ADR 0007 is taken by the owner's origin-TLS change. Step 2's canonical-metre decision is recorded retroactively in **ADR 0008** (committed on `feat/distance-units`), and Step 3's `COMPLETION` design in **ADR 0009**.
- Release process: three sequential PRs into `main`, each merged with a merge commit after GitHub CI (`ruff` + `pytest`) passes. `gh` was authenticated via `git credential fill` from Windows Credential Manager.
- Step 3 requirements:
  - `COMPLETION` = user-facing label "Mark done". Fields: none beyond optional difficulty (1–10) plus the set itself. Sets only (`target_sets`), no reps/seconds/distance targets.
  - Rest defaults to 0 for `COMPLETION` items (Plan Items, ad-hoc session items, runner add-exercise).
  - Runner set screen for `COMPLETION`: one tap ("Mark done") logs the set; a second button "Mark all sets done" completes all remaining planned sets for that Session Exercise.
  - Mobility is a 13th seeded `MuscleGroup` created by a data migration; ~10 seeded mobility exercises with `primary = Mobility` and `tracking_type = COMPLETION`.
  - Mobility sets count in session set totals and weekly volume (sets, under Mobility) but contribute nothing to tonnage.

## Step 3 checklist

- [ ] Branch `feat/mobility-tracking`
- [ ] ADR 0008 (distance units / canonical metres) and ADR 0009 (completion tracking & mobility)
- [ ] `TrackingType.COMPLETION` + migration (alter choices; seed Mobility group; seed 10 mobility exercises via data migration or `seed_exercises` — both)
- [ ] `clean_item_targets` for `COMPLETION` (sets only, rest default 0); forms (`PlanItemForm`, `SessionItemForm`, inline `ExerciseForm` defaults); runner `add_exercise`
- [ ] `validate_set_fields` `COMPLETION` branch (difficulty only) and `SetLog.display_value`, `target_summary`, `goal_label`, progression prefill/last-time
- [ ] `runner.mark_all_sets_done` service + view + URL + template button + tests
- [ ] Templates: `_set_form.html`, `_set_fields.html`, `_session_item_row.html`, `plans/item_form.html`, `exercises/form.html`, `exercises/detail.html` (non-PR text)
- [ ] Seed JSON + `seed_exercises` (already generic via `tracking_type`; verify COMPLETION seeds)
- [ ] Tests updated (12 → 13 muscle groups, seed count) and added (service, views, auth/isolation, volume not tonnage)
- [ ] Docs: PRD, TECH_SPEC, DESIGN, CHANGELOG
- [ ] `ruff check .`, `ruff format --check .`, `pytest` all green; commit
