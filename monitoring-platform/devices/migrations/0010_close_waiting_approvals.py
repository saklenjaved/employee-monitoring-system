"""The employee is no longer asked to approve monitoring (owner, 2026-12-08), so requests still waiting are closed."""
from django.db import migrations


def close_waiting_approvals(apps, schema_editor):
    MonitoringStart = apps.get_model("devices", "MonitoringStart")
    MonitoringStart.objects.filter(status="awaiting_consent").update(status="expired")


class Migration(migrations.Migration):
    dependencies = [("devices", "0009_monitoring_consent")]

    operations = [migrations.RunPython(close_waiting_approvals, migrations.RunPython.noop)]
