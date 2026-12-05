from django.contrib.auth.models import User
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Synchronize model permissions for existing non-superuser portal admins."

    def handle(self, **options):
        from accounts.roles import portal_admin_group

        group = portal_admin_group()
        users = list(User.objects.filter(is_staff=True, is_superuser=False))
        group.user_set.add(*users)
        self.stdout.write(f"Staff-права синхронизированы: {len(users)}.")
