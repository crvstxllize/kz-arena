from core.cache import versioned
from django.core.cache import cache

from .models import Article


def personal_feed(user):
    def select_ids():
        subscribed_teams = user.subscriptions.exclude(team=None).values("team_id")
        return list(Article.objects.filter(status=Article.STATUS_PUBLISHED, teams__in=subscribed_teams)
                    .order_by("-published_at", "-pk").values_list("pk", flat=True).distinct()[:20])

    subscription_version = cache.get(f"feed:user:{user.pk}:version")
    ids = versioned("feed", (user.pk, subscription_version), 60, select_ids)
    # Check current publication and membership again before serving a cached list.
    subscribed = user.subscriptions.exclude(team=None).values("team_id")
    return (Article.objects.filter(pk__in=ids, status=Article.STATUS_PUBLISHED, teams__in=subscribed)
            .select_related("author", "author__profile")
            .prefetch_related("teams", "categories", "tags")
            .order_by("-published_at", "-pk").distinct())
