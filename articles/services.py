from .models import Article


def personal_feed(user):
    subscribed_teams = user.subscriptions.exclude(team=None).values("team_id")
    return (Article.objects.filter(status=Article.STATUS_PUBLISHED, teams__in=subscribed_teams)
            .select_related("author", "author__profile")
            .prefetch_related("teams", "categories", "tags")
            .order_by("-published_at", "-pk").distinct()[:20])
