"""`manage.py runserver` keeps the dashboard totals up to date, with no second script."""
from io import StringIO
from unittest import mock

from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import Command as StaticFilesRunserver
from django.core.management import get_commands, load_command_class
from django.test import SimpleTestCase, TestCase, override_settings

from analytics.management.commands import runserver
from analytics.models import SummaryRun


class WhichCommandTests(SimpleTestCase):
    def test_runserver_on_a_developer_computer_is_the_one_that_builds_totals(self):
        self.assertEqual(get_commands()["runserver"], "analytics")
        self.assertIsInstance(load_command_class("analytics", "runserver"), runserver.Command)

    def test_the_production_settings_neither_replace_runserver_nor_start_a_builder(self):
        from config import settings as production

        self.assertLess(production.INSTALLED_APPS.index("django.contrib.staticfiles"),
                        production.INSTALLED_APPS.index("analytics"))
        self.assertFalse(hasattr(production, "AUTO_SUMMARY_SECONDS"))

    def test_every_app_is_still_installed_once(self):
        self.assertEqual(len(settings.INSTALLED_APPS), len(set(settings.INSTALLED_APPS)))


class StartTests(SimpleTestCase):
    def run_server(self):
        with mock.patch.object(StaticFilesRunserver, "inner_run") as serve, mock.patch("threading.Thread") as thread:
            runserver.Command(stdout=StringIO()).inner_run()
        serve.assert_called_once()
        return thread

    @override_settings(AUTO_SUMMARY_SECONDS=15)
    def test_one_background_builder_that_stops_with_the_server(self):
        thread = self.run_server()
        thread.assert_called_once_with(target=runserver.build_totals_forever, args=(15,), daemon=True)
        thread.return_value.start.assert_called_once_with()

    @override_settings(AUTO_SUMMARY_SECONDS=0)
    def test_zero_turns_it_off(self):
        self.run_server().assert_not_called()


class StaticFileTests(SimpleTestCase):
    """With DEBUG off, plain `runserver` once answered 404 for app.js, so no chart was drawn."""

    @override_settings(DEBUG=False)
    def test_a_developer_server_sends_the_scripts_with_debug_off(self):
        from django.test import RequestFactory

        command = runserver.Command(stdout=StringIO())
        with mock.patch.object(StaticFilesRunserver, "inner_run", autospec=True) as serve, \
                mock.patch("threading.Thread"), override_settings(AUTO_SUMMARY_SECONDS=15):
            command.inner_run(use_static_handler=True, insecure_serving=False)
        handler = command.get_handler(**serve.call_args.kwargs)
        response = handler.get_response(RequestFactory().get("/static/js/app.js"))
        self.assertEqual(response.status_code, 200)
        response.close()

    @override_settings(AUTO_SUMMARY_SECONDS=0, DEBUG=False)
    def test_a_server_without_the_builder_does_not_change_how_files_are_served(self):
        with mock.patch.object(StaticFilesRunserver, "inner_run") as serve:
            runserver.Command(stdout=StringIO()).inner_run(insecure_serving=False)
        self.assertEqual(serve.call_args.kwargs, {"insecure_serving": False})


class BuilderTests(TestCase):
    def test_a_pass_records_that_the_totals_are_new_and_it_comes_round_again(self):
        with mock.patch("time.sleep", side_effect=[None, KeyboardInterrupt]) as sleep, \
                mock.patch("analytics.management.commands.build_summaries.close_old_connections"):
            runserver.build_totals_forever(15)
        self.assertEqual(sleep.call_args_list, [mock.call(15), mock.call(15)])
        self.assertTrue(SummaryRun.objects.exists())
