from django.db import migrations


def add_mobility_muscle_group(apps, schema_editor):
    """Add Mobility as the 13th muscle group (F-14), after Cardio."""
    MuscleGroup = apps.get_model("exercises", "MuscleGroup")
    MuscleGroup.objects.update_or_create(
        slug="mobility",
        defaults={"name": "Mobility", "display_order": 13},
    )


class Migration(migrations.Migration):
    dependencies = [
        ("exercises", "0004_completion_tracking_type"),
    ]

    operations = [
        # No-op reverse: deleting the group would fail if exercises use it.
        migrations.RunPython(add_mobility_muscle_group, migrations.RunPython.noop),
    ]
