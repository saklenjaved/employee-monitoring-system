from django.core.management.base import BaseCommand

from notifications.scheduled import send_all


class Command(BaseCommand):
    help = "Send the offline-PC notices and the weekly setup summary. Safe to run often."

    def handle(self, *args, **options):
        send_all()
