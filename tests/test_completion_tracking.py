"""F-14: COMPLETION (\"Mark done\") tracking and Mobility muscle group."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.exercises.forms import ExerciseForm
from apps.exercises.models import Exercise
from apps.plans.forms import PlanItemForm
from apps.plans.models import ScheduledWorkout
from apps.plans.services import plans as plan_services
from apps.stats.services import aggregations as stats_aggregations
from apps.workouts.forms import SessionItemForm, SetLogForm
from apps.workouts.models import Session, SessionExercise, SetLog
from apps.workouts.services import (
    progression,
    records,
    runner,
    summary,
)
from apps.workouts.services import (
    sessions as session_services,
)
from tests.factories import add_exercise as factory_add_exercise
from tests.factories import make_session

TODAY = date(2026, 11, 9)


def _start_session(user, mobility_exercise, *, target_sets=3, rest_seconds=0, order=0):
    session = Session.objects.create(
        user=user,
        kind=Session.Kind.UNSCHEDULED,
        title="Mobility flow",
        performed_date=TODAY,
        status=Session.Status.IN_PROGRESS,
    )
    session_exercise = SessionExercise.objects.create(
        session=session,
        exercise=mobility_exercise,
        order=order,
        target_sets=target_sets,
        planned_sets=target_sets,
        rest_seconds=rest_seconds,
    )
    return session, session_exercise


# --- Targets and forms ------------------------------------------------------


@pytest.mark.django_db
def test_clean_item_targets_completion_keeps_only_sets_and_defaults_rest_to_zero(
    mobility_exercise,
):
    cleaned = plan_services.clean_item_targets(
        mobility_exercise,
        target_sets=4,
        rep_min=8,
        rep_max=12,
        target_seconds=45,
        target_distance_m=Decimal("100"),
        rest_seconds=None,
    )

    assert cleaned["target_sets"] == 4
    assert cleaned["rep_min"] is None
    assert cleaned["rep_max"] is None
    assert cleaned["target_seconds"] is None
    assert cleaned["target_distance_m"] is None
    assert cleaned["rest_seconds"] == 0


@pytest.mark.django_db
def test_clean_item_targets_completion_preserves_explicit_rest_and_validates_sets(
    mobility_exercise,
):
    cleaned = plan_services.clean_item_targets(
        mobility_exercise,
        target_sets=2,
        rest_seconds=30,
    )
    assert cleaned["rest_seconds"] == 30

    with pytest.raises(ValidationError):
        plan_services.clean_item_targets(
            mobility_exercise,
            target_sets=0,
            rest_seconds=0,
        )


@pytest.mark.django_db
def test_plan_item_service_saves_completion_targets(plan_day, mobility_exercise, user):
    item = plan_services.add_item(
        user,
        plan_day,
        exercise=mobility_exercise,
        target_sets=3,
        rep_min=10,
        rep_max=10,
        target_distance_m=Decimal("50"),
        rest_seconds=None,
    )

    item.refresh_from_db()
    assert item.target_sets == 3
    assert item.rep_min is None
    assert item.rep_max is None
    assert item.target_seconds is None
    assert item.target_distance_m is None
    assert item.rest_seconds == 0
    assert item.target_summary == "3 sets"


@pytest.mark.django_db
def test_plan_item_form_defaults_rest_to_zero_for_completion(plan_day, mobility_exercise, user):
    form = PlanItemForm(
        user=user,
        day=plan_day,
        initial={"exercise": mobility_exercise.pk},
    )
    assert form.initial["rest_seconds"] == 0

    bound = PlanItemForm(
        {
            "exercise": mobility_exercise.pk,
            "target_sets": "3",
            "rep_min": "5",
            "rep_max": "10",
            "target_seconds": "40",
            "target_distance": "2.5",
            "rest_seconds": "",
            "notes": "Easy",
        },
        user=user,
        day=plan_day,
    )
    assert bound.is_valid(), bound.errors
    assert bound.cleaned_data["rest_seconds"] == 0
    assert bound.cleaned_data["rep_min"] is None
    assert bound.cleaned_data["target_seconds"] is None
    assert bound.cleaned_data["target_distance_m"] is None


@pytest.mark.django_db
def test_session_item_form_uses_settings_rest_except_for_completion(
    user, mobility_exercise, seeded_exercise
):
    from apps.accounts.services.settings import get_settings

    settings = get_settings(user)
    settings.default_rest_seconds = 75
    settings.save(update_fields=["default_rest_seconds"])

    completion_form = SessionItemForm(
        {
            "exercise": mobility_exercise.pk,
            "target_sets": "2",
            "rest_seconds": "",
        },
        user=user,
    )
    assert completion_form.is_valid(), completion_form.errors
    assert completion_form.cleaned_data["rest_seconds"] == 0
    assert completion_form.cleaned_data["target_sets"] == 2

    strength_form = SessionItemForm(
        {
            "exercise": seeded_exercise.pk,
            "target_sets": "3",
            "rep_min": "8",
            "rep_max": "10",
            "rest_seconds": "",
        },
        user=user,
    )
    assert strength_form.is_valid(), strength_form.errors
    assert strength_form.cleaned_data["rest_seconds"] == 75


@pytest.mark.django_db
def test_exercise_form_accepts_mark_done_tracking_type(user, muscles):
    form = ExerciseForm(
        {
            "name": "Banded Lateral Walk",
            "primary_muscle": muscles["Glutes"].pk,
            "tracking_type": Exercise.TrackingType.COMPLETION,
            "secondary_muscles": [],
        },
        user=user,
    )
    assert form.is_valid(), form.errors
    assert form.cleaned_data["tracking_type"] == Exercise.TrackingType.COMPLETION


# --- Set validation and single-set logging ---------------------------------


@pytest.mark.django_db
def test_validate_set_fields_completion_ignores_other_fields():
    values = runner.validate_set_fields(
        Exercise.TrackingType.COMPLETION,
        {
            "weight_lb": "50",
            "reps": "12",
            "duration": "2:00",
            "distance": "1.5",
            "difficulty": "7",
        },
        distance_unit="MI",
    )
    assert values == {
        "weight_lb": None,
        "reps": None,
        "duration_seconds": None,
        "distance_m": None,
        "difficulty": 7,
    }

    empty = runner.validate_set_fields(Exercise.TrackingType.COMPLETION, {}, distance_unit="MI")
    assert empty["difficulty"] is None
    assert empty["weight_lb"] is None

    for bad in ("0", "11", "hard"):
        with pytest.raises(ValidationError):
            runner.validate_set_fields(
                Exercise.TrackingType.COMPLETION,
                {"difficulty": bad},
                distance_unit="MI",
            )


@pytest.mark.django_db
def test_log_set_completion_stores_only_difficulty_and_displays_done(user, mobility_exercise):
    session, session_exercise = _start_session(user, mobility_exercise, target_sets=2)

    log = runner.log_set(
        session,
        session_exercise,
        {"difficulty": "4", "weight_lb": "30", "reps": "9"},
    )

    assert log.status == SetLog.Status.DONE
    assert log.set_number == 1
    assert log.difficulty == 4
    assert log.weight_lb is None
    assert log.reps is None
    assert log.duration_seconds is None
    assert log.distance_m is None
    assert log.display_value == "Done"
    session_exercise.refresh_from_db()
    assert session_exercise.status == SessionExercise.Status.IN_PROGRESS
    assert session_exercise.target_summary == "2 sets"
    assert session_exercise.goal_label == "Goal 2 sets"


# --- Mark all sets done ------------------------------------------------------


@pytest.mark.django_db
def test_mark_all_sets_done_logs_all_remaining_planned_sets(user, mobility_exercise):
    session, session_exercise = _start_session(user, mobility_exercise, target_sets=3)

    created = runner.mark_all_sets_done(session, session_exercise)

    assert created == 3
    logs = list(session_exercise.sets.order_by("set_number"))
    assert [log.set_number for log in logs] == [1, 2, 3]
    assert all(log.status == SetLog.Status.DONE for log in logs)
    assert all(not log.is_extra for log in logs)
    session_exercise.refresh_from_db()
    assert session_exercise.status == SessionExercise.Status.DONE
    assert runner.next_step(session) is None


@pytest.mark.django_db
def test_mark_all_sets_done_keeps_logged_sets_and_touches_no_skipped_sets(user, mobility_exercise):
    session, session_exercise = _start_session(user, mobility_exercise, target_sets=3)
    first = runner.log_set(session, session_exercise, {"difficulty": "8"})
    runner.skip_set(session, session_exercise)

    # Pass a prefetched instance so we prove stale ``sets`` caches are ignored.
    prefetched = SessionExercise.objects.prefetch_related("sets").get(pk=session_exercise.pk)
    created = runner.mark_all_sets_done(session, prefetched)

    assert created == 1
    first.refresh_from_db()
    assert first.status == SetLog.Status.DONE
    assert first.difficulty == 8
    assert session_exercise.sets.get(set_number=2).status == SetLog.Status.SKIPPED
    third = session_exercise.sets.get(set_number=3)
    assert third.status == SetLog.Status.DONE
    assert third.difficulty is None
    prefetched.refresh_from_db()
    assert prefetched.status == SessionExercise.Status.DONE


@pytest.mark.django_db
def test_mark_all_sets_done_is_idempotent_and_handles_extra_sets(user, mobility_exercise):
    session, session_exercise = _start_session(user, mobility_exercise, target_sets=2)
    runner.log_set(session, session_exercise, {})
    runner.add_set(session, session_exercise)  # target_sets 3, planned_sets 2

    assert runner.mark_all_sets_done(session, session_exercise) == 2
    assert runner.mark_all_sets_done(session, session_exercise) == 0

    logs = list(session_exercise.sets.order_by("set_number"))
    assert [log.set_number for log in logs] == [1, 2, 3]
    assert [log.is_extra for log in logs] == [False, False, True]
    assert all(log.status == SetLog.Status.DONE for log in logs)


@pytest.mark.django_db
def test_mark_all_sets_done_rejects_wrong_type_finished_session_and_foreign_exercise(
    user, other_user, mobility_exercise, seeded_exercise
):
    session, session_exercise = _start_session(user, mobility_exercise, target_sets=2)
    strength_se = SessionExercise.objects.create(
        session=session,
        exercise=seeded_exercise,
        order=1,
        target_sets=2,
        planned_sets=2,
    )

    with pytest.raises(ValidationError):
        runner.mark_all_sets_done(session, strength_se)

    _, other_se = _start_session(other_user, mobility_exercise, target_sets=2)
    with pytest.raises(ValidationError):
        runner.mark_all_sets_done(session, other_se)
    assert not other_se.sets.exists()

    runner.finish_session(session)
    with pytest.raises(ValidationError):
        runner.mark_all_sets_done(session, session_exercise)
    assert session_exercise.sets.filter(status=SetLog.Status.DONE).count() == 0


# --- Ad-hoc add and session snapshots ---------------------------------------


@pytest.mark.django_db
def test_runner_add_exercise_completion_rest_defaults_to_zero(user, mobility_exercise):
    session, _ = _start_session(user, mobility_exercise, target_sets=1)
    session_exercises_before = session.session_exercises.count()

    added = runner.add_exercise(
        session,
        mobility_exercise,
        target_sets=4,
        rep_min=5,
        rep_max=10,
        target_seconds=30,
        target_distance_m=Decimal("10"),
        rest_seconds=None,
    )

    assert added.target_sets == 4
    assert added.rest_seconds == 0
    assert added.rep_min is None
    assert added.rep_max is None
    assert added.target_seconds is None
    assert added.target_distance_m is None
    assert session.session_exercises.count() == session_exercises_before + 1

    explicit = runner.add_exercise(session, mobility_exercise, rest_seconds=20)
    assert explicit.rest_seconds == 20


@pytest.mark.django_db
def test_plan_snapshot_copies_completion_targets_and_is_immutable(
    user, active_plan, active_plan_day, mobility_exercise
):
    plan_item = plan_services.add_item(
        user,
        active_plan_day,
        exercise=mobility_exercise,
        target_sets=3,
        rest_seconds=None,
    )
    workout = ScheduledWorkout.objects.create(
        user=user,
        plan=active_plan,
        plan_day=active_plan_day,
        scheduled_date=TODAY,
    )

    session = runner.start_scheduled_session(user, workout)
    snapshot = session.session_exercises.get()

    assert snapshot.target_sets == 3
    assert snapshot.rep_min is None
    assert snapshot.rep_max is None
    assert snapshot.target_seconds is None
    assert snapshot.target_distance_m is None
    assert snapshot.rest_seconds == 0

    plan_item.target_sets = 5
    plan_item.save(update_fields=["target_sets"])
    snapshot.refresh_from_db()
    assert snapshot.target_sets == 3


@pytest.mark.django_db
def test_unscheduled_and_retro_items_default_completion_rest_to_zero(user, mobility_exercise):
    live = session_services.start_unscheduled_session(
        user,
        title="Morning mobility",
        items=[{"exercise": mobility_exercise, "target_sets": 2, "rest_seconds": None}],
    )
    live_item = live.session_exercises.get()
    assert live_item.rest_seconds == 0
    assert live_item.target_sets == 2
    runner.finish_session(live)

    retro = session_services.create_retro_session(
        user,
        title="Yesterday mobility",
        performed_date=date(2026, 11, 8),
        items=[{"exercise": mobility_exercise, "target_sets": 4}],
    )
    assert retro.session_exercises.get().rest_seconds == 0


# --- Progression, PRs, summary, and weekly volume ---------------------------


@pytest.mark.django_db
def test_progression_prefill_and_increase_flag_ignore_completion(user, mobility_exercise, plan_day):
    past = make_session(user, day=date(2026, 11, 2), plan_day=plan_day, title="Mobility")
    factory_add_exercise(past, mobility_exercise, [{"difficulty": 8}, {"difficulty": 7}, {}])

    session, session_exercise = _start_session(user, mobility_exercise, target_sets=2)

    assert progression.prefill(user, session_exercise, 1) == {
        "weight_lb": None,
        "reps": None,
        "duration_seconds": None,
        "distance_m": None,
    }
    assert progression.last_time_display(user, session_exercise) == "Done ×3"
    assert not progression.increase_flag(session_exercise)


@pytest.mark.django_db
def test_summary_counts_mobility_sets_but_zero_tonnage_and_no_prs(
    user, mobility_exercise, seeded_exercise
):
    session = make_session(user, day=TODAY, title="Mixed session")
    # Simulate even a stray weight on a Mobility set: it still never adds tonnage.
    mob = factory_add_exercise(
        session,
        mobility_exercise,
        [
            {"difficulty": 4, "weight_lb": "100", "reps": "10"},
            {"difficulty": 6},
            {"difficulty": 5},
        ],
        target_sets=3,
        rest_seconds=0,
    )
    factory_add_exercise(
        session,
        seeded_exercise,
        [{"weight_lb": "100", "reps": "5"}],
        target_sets=1,
        rep_min=5,
        rep_max=5,
        order=1,
    )

    result = summary.build_summary(session)

    assert result.done_sets == 4
    assert result.volume == Decimal("500")
    muscles = {row.slug: row for row in result.muscles}
    assert muscles["mobility"].sets == 3
    assert result.avg_difficulty == 5.0
    assert all(pr.exercise.pk != mobility_exercise.pk for pr in result.prs)
    assert all(ex.exercise.pk != mobility_exercise.pk for ex in result.increase_exercises)
    assert mob.target_summary == "3 sets"
    assert stats_aggregations.top_set_chart(user, mobility_exercise, "all")["labels"] == []
    assert records.prs_for_exercise(user, mobility_exercise).heaviest is None
    assert all(
        row["exercise"].pk != mobility_exercise.pk for row in stats_aggregations.record_table(user)
    )


@pytest.mark.django_db
def test_weekly_volume_counts_mobility_in_sets_only(user, mobility_exercise):
    session = make_session(user, day=TODAY, title="Mobility session")
    factory_add_exercise(
        session,
        mobility_exercise,
        [{"weight_lb": "50", "reps": "5"}, {}],
        target_sets=2,
        rest_seconds=0,
    )

    sets_data = stats_aggregations.weekly_volume(user, metric="sets", today=TODAY)
    mobility_series = next(entry for entry in sets_data["series"] if entry["slug"] == "mobility")
    assert mobility_series["name"] == "Mobility"
    assert mobility_series["total"] == 2
    assert sets_data["unit"] == "sets"

    tonnage_data = stats_aggregations.weekly_volume(user, metric="tonnage", today=TODAY)
    assert all(entry["slug"] != "mobility" for entry in tonnage_data["series"])


# --- Views -------------------------------------------------------------------


@pytest.mark.django_db
def test_runner_page_shows_mark_done_actions_without_other_inputs(client, user, mobility_exercise):
    session, _ = _start_session(user, mobility_exercise, target_sets=3)
    client.force_login(user)

    response = client.get(reverse("session_run", args=[session.pk]))

    assert response.status_code == 200
    content = response.content.decode()
    assert ">Mark done<" in content
    assert "Mark all sets done" in content
    assert reverse("session_mark_all_done", args=[session.pk]) in content
    assert 'name="weight_lb"' not in content
    assert 'name="reps"' not in content
    assert 'name="distance"' not in content
    assert 'name="duration"' not in content


@pytest.mark.django_db
def test_session_log_set_completion_one_tap_without_rest_timer(client, user, mobility_exercise):
    session, session_exercise = _start_session(user, mobility_exercise, target_sets=3)
    client.force_login(user)

    plain = client.post(
        reverse("session_log_set", args=[session.pk]),
        {"exercise": session_exercise.pk},
    )
    assert plain.status_code == 302
    assert plain.url == reverse("session_run", args=[session.pk])

    htmx = client.post(
        reverse("session_log_set", args=[session.pk]),
        {"exercise": session_exercise.pk, "difficulty": "6"},
        HTTP_HX_REQUEST="true",
    )
    assert htmx.status_code == 200
    assert htmx.context["rest_seconds"] == 0
    assert session_exercise.sets.count() == 2
    assert session_exercise.sets.get(set_number=2).difficulty == 6


@pytest.mark.django_db
def test_session_mark_all_done_view_marks_remaining_and_redirects_or_swaps(
    client, user, mobility_exercise
):
    session, session_exercise = _start_session(user, mobility_exercise, target_sets=3)
    runner.log_set(session, session_exercise, {"difficulty": "7"})
    client.force_login(user)
    url = reverse("session_mark_all_done", args=[session.pk])

    assert client.get(url).status_code == 405

    response = client.post(
        url,
        {"exercise": session_exercise.pk},
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    session_exercise.refresh_from_db()
    assert session_exercise.status == SessionExercise.Status.DONE
    assert session_exercise.sets.filter(status=SetLog.Status.DONE).count() == 3
    assert session_exercise.sets.get(set_number=1).difficulty == 7

    # Second tap is a safe no-op via the view (now ``next_step`` is None -> completion card).
    again = client.post(url, {"exercise": session_exercise.pk})
    assert again.status_code == 302
    assert session_exercise.sets.count() == 3


@pytest.mark.django_db
def test_session_mark_all_done_view_rejects_non_completion_with_message(
    client, user, seeded_exercise
):
    session, _ = _start_session(user, seeded_exercise, target_sets=2)
    session_exercise = session.session_exercises.get()
    client.force_login(user)

    response = client.post(
        reverse("session_mark_all_done", args=[session.pk]),
        {"exercise": session_exercise.pk},
    )
    assert response.status_code == 302
    assert session_exercise.sets.count() == 0


@pytest.mark.django_db
def test_mark_all_done_requires_auth_and_scopes_session_and_exercise_to_user(
    client, user, other_user, mobility_exercise
):
    url = reverse("session_mark_all_done", args=[1])
    assert client.post(url, {}).status_code == 302

    other_session, other_se = _start_session(other_user, mobility_exercise, target_sets=3)
    own_session, own_se = _start_session(user, mobility_exercise, target_sets=3)
    client.force_login(user)

    # Other user's session id -> 404.
    assert (
        client.post(
            reverse("session_mark_all_done", args=[other_session.pk]),
            {"exercise": other_se.pk},
        ).status_code
        == 404
    )
    # Other user's exercise id posted under my session -> 404.
    assert (
        client.post(
            reverse("session_mark_all_done", args=[own_session.pk]),
            {"exercise": other_se.pk},
        ).status_code
        == 404
    )
    assert not other_se.sets.exists()
    assert not own_se.sets.exists()


@pytest.mark.django_db
def test_history_manual_add_and_edit_work_for_completion(client, user, mobility_exercise):
    session = make_session(user, day=TODAY, title="Past mobility")
    session_exercise = factory_add_exercise(
        session,
        mobility_exercise,
        [{}],
        target_sets=2,
        rest_seconds=0,
    )
    client.force_login(user)

    added = client.post(
        reverse("set_add", args=[session.pk]),
        {"exercise": session_exercise.pk, "difficulty": "5"},
    )
    assert added.status_code == 302
    second = session_exercise.sets.get(set_number=2)
    assert second.status == SetLog.Status.DONE
    assert second.difficulty == 5
    assert second.display_value == "Done"

    edited = client.post(
        reverse("set_edit", args=[second.pk]),
        {"difficulty": "9"},
    )
    assert edited.status_code == 302
    second.refresh_from_db()
    assert second.difficulty == 9

    form = SetLogForm({"difficulty": "12"}, tracking_type=Exercise.TrackingType.COMPLETION)
    assert not form.is_valid()


@pytest.mark.django_db
def test_session_builders_save_one_completion_exercise_with_zero_rest(
    client, user, mobility_exercise
):
    client.force_login(user)
    response = client.post(
        reverse("session_new"),
        {
            "title": "Ankle and hips",
            "tags": [],
            "items-TOTAL_FORMS": "1",
            "items-INITIAL_FORMS": "0",
            "items-MIN_NUM_FORMS": "0",
            "items-MAX_NUM_FORMS": "1000",
            "items-0-exercise": str(mobility_exercise.pk),
            "items-0-target_sets": "2",
            "items-0-rest_seconds": "",
        },
    )
    assert response.status_code == 302, (
        response.context["formset"].errors if response.context else ""
    )
    session = Session.objects.get(user=user)
    item = session.session_exercises.get()
    assert item.exercise == mobility_exercise
    assert item.target_sets == 2
    assert item.rest_seconds == 0
