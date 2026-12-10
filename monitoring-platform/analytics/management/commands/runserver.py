"""The development server, which also keeps the dashboard totals up to date.

The dashboards read daily totals that `build_summaries` makes from the agents' events. On a developer computer
this runs it in the background of `manage.py runserver`, so nobody has to start it by hand. A real server
uses its own scheduler and never runs this file (see settings_local.py).
"""
import os
import threading

from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import Command as StaticFilesRunserver
from django.core.management import call_command


def build_totals_forever(every):
    with open(os.devnull, "w") as quiet:  # one line every few seconds would hide the server's request log
        call_command("build_summaries", every=every, stdout=quiet)


class Command(StaticFilesRunserver):
    def inner_run(self, *args, **options):
        # inner_run is the process that serves requests, so the auto-reloader does not start a second builder.
        every = getattr(settings, "AUTO_SUMMARY_SECONDS", 0)
        if every:
            threading.Thread(target=build_totals_forever, args=(every,), daemon=True).start()
            self.stdout.write(f"Dashboard totals are built automatically every {every} seconds.")
            # With DEBUG off (a server shared through a tunnel) Django would answer 404 for app.js,
            # and every chart would stay empty. This is the same as typing --insecure.
            options["insecure_serving"] = True
        super().inner_run(*args, **options)
