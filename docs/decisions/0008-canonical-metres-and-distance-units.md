# 0008 — Canonical metres and per-item snapshotted distance units

- **Status:** Accepted
- **Date:** 2026-12-30

## Context

F-13 adds distance units so yard-based work (sled pushes, carries) and metric work can be logged alongside miles. A single exercise also needs a sensible default unit that an individual Plan Item or session can override (for example, a sled push in yards on one day and metres on another). History must not change when the user later edits an exercise's default unit.

Storing whatever unit the user typed into `distance_mi` would either force a unit column next to every distance or mix units inside one numeric column. Storing miles only and converting yards on input/display makes yard distances awkward to round-trip (15 yd is 0.0085228 mi, which rounds to 0.01 mi at two decimals and misdisplays on readback). Feet were requested implicitly by some carry conventions, but the owner scoped units to miles, yards, and metres only.

At the same time, `WEIGHT_DISTANCE` conflated loaded carries and sled work with weight-and-distance requirements: a sled push on turf is often tracked by distance or steps alone, with optional load, and never by duration.

ADR 0007 is reserved for the origin TLS change, which landed on the Step 2 branch before this ADR was written; this decision is therefore recorded as ADR 0008.

## Decision

- **Store distance canonically in metres.** `PlanItem.target_distance_m` and `SetLog.distance_m` (plus `SessionExercise.target_distance_m`) are `Decimal(12, 4)` metres. `1 mi = 1609.344 m` and `1 yd = 0.9144 m` exactly, so 4 decimal places hold 1/100 m precision for mile inputs (`2.48 mi` → `3991.1731 m`). Conversion lives in one module, `apps/exercises/services/units.py` (`to_meters`, `from_meters`, `display_value`, `format_distance`, `normalize_unit`). No raw conversion constants in views or templates.
- **Three units only:** `DistanceUnit` is `MI`, `YD`, `M`. No feet.
- **Defaults and overrides.** `Exercise.default_distance_unit` is the exercise-level default (`MI` for cardio, `YD` for seeded sled/carry exercises). `PlanItem.distance_unit` and `SessionExercise.distance_unit` hold the chosen unit (blank/"Exercise default" on forms resolves to the exercise default at save time). `SessionExercise` snapshots both `distance_unit` and `target_distance_m` at start; `SetLog` reads `session_exercise.distance_unit` and never reads `Exercise` or `PlanItem` targets to format a logged set.
- **Display values are converted from metres for their unit.** `display_value` strips trailing zeros and quantizes per unit (4 dp max) so `2.48 mi` displays as `2.48` and `15 yd` displays as `15` in its own unit. Set and item forms submit display-unit `distance` / `target_distance`, and services/forms convert to metres before calling `clean_item_targets` or `validate_set_fields`.
- **`DISTANCE` replaces `WEIGHT_DISTANCE`.** A `DISTANCE` set accepts distance, steps (`reps` column, labelled "Steps (each way)"), or both; `weight_lb` is optional and `duration_seconds` is always `None`. Steps alone are valid; weight alone is rejected. Plan targets for `DISTANCE` are `target_sets` plus an optional `target_distance_m`. `CARDIO` still requires duration or distance (at least one) and always uses `target_sets = 1` on plan items.
- **Migration.** A data migration rewrites `WEIGHT_DISTANCE` rows to `DISTANCE`, sets sled/carry seed defaults to `YD`, and multiplies all stored mile distances (which were all `MI` before this change) by `1609.344`. Reverse migration divides metres back to miles rounded to 2 dp and restores `WEIGHT_DISTANCE`.

## Alternatives considered

- **Store a decimal value plus a unit on every SetLog.** Rejected: duplicates unit state that is already snapshotted on `SessionExercise`, complicates sum/range queries in SQL, and invites rows whose value unit and unit column disagree. Canonical metres keeps columns unit-consistent.
- **Keep storing miles as canonical.** Rejected: yard values round-trip poorly at small decimals and yard-first exercises would display ugly fractions.
- **Separate `steps` column on SetLog.** Rejected: steps are the count dimension for `DISTANCE` the same way reps are for `WEIGHT_REPS`; reusing `reps` keeps progression/history/edit code and DB constraints unchanged, with only the label changing ("Steps (each way)").
- **Include feet (`FT`).** Rejected for now per scope: only `MI`, `YD`, and `M` are supported.

## Consequences

- `DistanceUnit` lives in `apps.exercises.models` and is imported by `plans` and `workouts` models and forms.
- Distance values in the DB are metres with 4 decimals, so SQL arithmetic stays unit-safe, while templates always format through `format_distance` / `distance_unit_short`.
- Because `reps` holds steps for `DISTANCE`, rep-based progression only applies where reps mean reps: the increase flag checks `WEIGHT_REPS` and `BODYWEIGHT` only. `records.py` tracks weight-based PRs for `WEIGHT_REPS` and `DISTANCE` when a weight is present; distance PRs and distance-over-time charts are deferred.
- `SessionItemForm` and `PlanItemForm` convert display `target_distance` to `target_distance_m` in `clean()` and rely on the services (`add_item`, `update_item`, `sessions._target_kwargs`) to persist it rather than `ModelForm.save()` alone.
