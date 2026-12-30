# 0009 — COMPLETION ("Mark done") tracking and Mobility muscle group

- **Status:** Accepted
- **Date:** 2026-12-30

## Context

Mobility and flexibility work (stretches, hip switches, controlled rotations, holds done for feel rather than a clock) is tracked by completing sets or passes, not by load, reps, duration, or distance. Using `BODYWEIGHT` or `TIMED` forces placeholder numbers, pre-fills/last-time strings that don't fit, and potential PR or tonnage noise. Mobility work also flows quickly with little or no rest, and logging a whole stretch routine one field at a time is slow on a phone.

## Decision

1. **Tracking type:** add `Exercise.TrackingType.COMPLETION = "COMPLETION"` with the user-facing label **Mark done** (`max_length=20` unchanged; migration `exercises.0004_completion_tracking_type` updates `choices`).
2. **Targets:** `COMPLETION` items carry `target_sets` and rest only. `clean_item_targets`, `sessions._target_kwargs`, and `runner.add_exercise` clear `rep_min`, `rep_max`, `target_seconds`, and `target_distance_m` for `COMPLETION`. `PlanItemForm` and `SessionItemForm` show only exercise, sets, rest, and notes for `COMPLETION`, and default rest to `0` (setting it to `0` in the form input when a `COMPLETION` exercise is picked).
3. **Rest default:** when rest is omitted/blank, `COMPLETION` defaults to `0` seconds in `clean_item_targets`, `sessions._target_kwargs`, `SessionItemForm.clean`, and `runner.add_exercise`. Explicit non-zero rest is preserved everywhere. Other tracking types keep their existing defaults (user default rest in builders/add-exercise, `90` fallback in `clean_item_targets`).
4. **Set validation and display:** `validate_set_fields("COMPLETION", data)` returns `weight_lb`, `reps`, `duration_seconds`, and `distance_m` as `None` and validates optional `difficulty` (1–10). It never reads weight/reps/duration/distance keys for `COMPLETION`. `SetLogForm` and `_set_fields.html` show only difficulty for `COMPLETION`. `SetLog.display_value` is `"Done"`.
5. **Runner actions:**
   - The main submit button reads **Mark done** and posts to the existing `session_log_set` endpoint with optional difficulty (difficulty lives on single-set logging only, so idempotent `client_id` replay stays unchanged).
   - A separate **Mark all sets done** button (`session_mark_all_done`, `POST /sessions/<id>/mark-all-done/`, `require_POST`) posts `exercise` and calls `runner.mark_all_sets_done(session, session_exercise)`.
   - `mark_all_sets_done` asserts the session is in progress, the `SessionExercise` belongs to that session, and tracking is `COMPLETION`. It bulk-creates `DONE` sets for `range(next_set_number, target_sets + 1)` (each with its own default `client_id` UUID, no difficulty), reloads the instance to clear prefetched `sets`, calls `refresh_status`, and returns the number created. It never alters already-logged `DONE` or `SKIPPED` sets, never forces `SKIPPED` status, and is a safe no-op (`0` created) when nothing remains below `target_sets`. After `Add set` raises `target_sets`, remaining new sets are also marked done and flagged `is_extra` when beyond `planned_sets`.
6. **Muscle group:** add **Mobility** (`slug="mobility"`, `display_order=13`) via data migration `exercises.0005_add_mobility_muscle_group` (`update_or_create` by slug, no-op reverse), making 13 fixed muscle groups.
7. **Seed exercises:** append 10 global mobility exercises (`primary="Mobility"`, `tracking_type="COMPLETION"`, secondary muscles drawn only from the existing groups) to `seed/exercises.json`, bringing the global library from 96 to 106: World's Greatest Stretch, 90/90 Hip Switch, Couch Stretch, Cat-Cow, Thoracic Open Book, Pigeon Pose, Deep Squat Hold, Knee-to-Wall Ankle Stretch, Cross-Body Shoulder Stretch, and Pec Doorway Stretch. No banded walk or banded slide exercises are seeded. Existing installs pick them up through `entrypoint.sh` (`migrate` then `seed_exercises`).
8. **Sets count, tonnage does not, no PRs/flags/charts:**
   - `COMPLETION` `DONE` sets count toward session set totals (`done_sets`, planned/extra/skipped math), summary average difficulty, and summary "Muscle groups worked" (`_muscle_rows`).
   - Exercises whose primary muscle is Mobility (`primary_muscle.slug == "mobility"`) count toward session set totals, Muscle sets, and `weekly_volume(metric="sets")`, but contribute `0` tonnage in `session_volume`, `build_summary`, and `weekly_volume(metric="tonnage")` — explicitly excluded by muscle slug in addition to tracking type, so stray weights on Mobility sets still add `0` tonnage.
   - `COMPLETION` earns no weight PRs, rep PRs, increase flags, or weight-over-time charts (`WEIGHT_TRACKING_TYPES` already excludes it; `increase_flag` already restricts to `WEIGHT_REPS`/`BODYWEIGHT`). `progression.prefill` returns all-`None` values for `COMPLETION` and `last_time_display` returns `"Done ×N"` (or `""` when last time had no done sets).

## Alternatives considered

- **Reuse `TIMED` (e.g., fixed 30 s holds) or `BODYWEIGHT` (1 rep):** rejected — forces fake targets, pre-fills seconds/reps, and leaks mobility work into rep semantics, last-time strings, and (for weighted variants) tonnage/PR logic.
- **Only per-set "Mark done" without "Mark all sets done":** rejected — stretching routines are commonly done as a continuous flow of N rounds, and tapping through N separate screens plus transitions adds friction without adding data.
- **Give difficulty on the mark-all button too:** rejected — a single difficulty applied blindly to many sets misrepresents per-set effort and complicates idempotency. Difficulty remains a per-set option on **Mark done**.
- **Add Mobility in `seed_exercises` rather than a migration:** rejected — muscle groups are fixed, `PROTECT` FK targets created by data migrations so they exist immediately after `migrate`, independent of seed runs and test fixtures.

## Consequences

- Two migrations (`0004` choices update, `0005` Mobility group) plus seed data must ship together; rollback of `0004`/`0005` does not delete logged `SetLog` rows.
- History, summary, and stats treat Mobility as a real volume-in-sets category and a zero-tonnage category, matching how users think about mobility consistency ("sets done") rather than load lifted.
- Non-goals remain untouched: no warm-up sets, no e1RM, no push notifications, no offline queue, no new dependencies.
