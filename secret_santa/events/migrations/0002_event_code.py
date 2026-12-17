"""Give every organization (Event) a unique organization code.

Existing events get a code first, then the column is made unique.
"""
import secrets

from django.db import migrations, models

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def fill_codes(apps, schema_editor):
    Event = apps.get_model("events", "Event")
    used = set(Event.objects.exclude(code=None).values_list("code", flat=True))
    for event in Event.objects.filter(code=None):
        code = "".join(secrets.choice(ALPHABET) for _ in range(8))
        while code in used:
            code = "".join(secrets.choice(ALPHABET) for _ in range(8))
        used.add(code)
        event.code = code
        event.save(update_fields=["code"])


class Migration(migrations.Migration):

    dependencies = [
        ("events", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="event",
            name="code",
            field=models.CharField(max_length=12, null=True, editable=False, verbose_name="organization code"),
        ),
        migrations.RunPython(fill_codes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="event",
            name="code",
            field=models.CharField(max_length=12, unique=True, editable=False, verbose_name="organization code"),
        ),
        migrations.AlterField(
            model_name="event",
            name="company_name",
            field=models.CharField(max_length=200, verbose_name="organization name"),
        ),
        migrations.AlterField(
            model_name="event",
            name="department",
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AlterField(
            model_name="event",
            name="expected_count",
            field=models.PositiveIntegerField(blank=True, null=True,
                                              help_text="Optional: number of employees expected to join"),
        ),
    ]
