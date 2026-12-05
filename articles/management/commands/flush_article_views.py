import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from articles.view_counts import flush_views


class Command(BaseCommand):
    help = "Persist Redis view counters. With --watch, repeat every 60 seconds."

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true")

    def handle(self, **options):
        if not settings.REDIS_URL:
            raise CommandError("REDIS_URL is required.")
        from redis.exceptions import RedisError

        while True:
            try:
                self.stdout.write(f"Views flushed: {flush_views()}")
            except RedisError as error:
                if not options["watch"]:
                    raise CommandError("Redis is not available.") from error
                self.stderr.write("Redis is not available. Retrying in 60 seconds.")
            if not options["watch"]:
                return
            time.sleep(60)
