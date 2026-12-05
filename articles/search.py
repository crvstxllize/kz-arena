from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db import connection
from django.db.models import F, Q

from taxonomy.registry import discipline_choices
from teams.models import Player, Team
from tournaments.catalog import public_matches, public_tournaments

from .models import Article

FILTERS = ("kind", "discipline", "category", "tag")


def article_filters(queryset, params):
    kind = params.get("kind", "")
    discipline = params.get("discipline", "")
    if kind in dict(Article.CONTENT_KIND_CHOICES):
        queryset = queryset.filter(kind=kind)
    if discipline and discipline in dict(discipline_choices(Article.DISCIPLINE_CHOICES)):
        queryset = queryset.filter(discipline=discipline)
    for label in ("category", "tag"):
        key = params.get(label, "")
        if key:
            related = "categories" if label == "category" else "tags"
            queryset = queryset.filter(**{related + "__slug": key})
    return queryset


def match_articles(queryset, query, *, ranked=False):
    if connection.vendor == "postgresql":
        words = SearchQuery(query, config="russian") | SearchQuery(query, config="simple")
        matches = queryset.filter(search_vector=words)
        if ranked:
            return matches.annotate(relevance=SearchRank(F("search_vector"), words)).order_by(
                "-relevance", "-published_at", "-pk",
            )
        return matches
    matches = queryset.filter(Q(title__icontains=query) | Q(excerpt__icontains=query) | Q(content__icontains=query))
    return matches.order_by("-published_at", "-pk") if ranked else matches


def global_results(term, filters, page):
    from core.cache import versioned

    def compute():
        articles = match_articles(
            article_filters(Article.objects.filter(status=Article.STATUS_PUBLISHED), filters),
            term, ranked=True,
        )
        teams = Team.objects.filter(is_active=True, name__icontains=term)
        players = Player.objects.filter(team__is_active=True, name__icontains=term)
        tournaments = public_tournaments().filter(name__icontains=term)
        matches = public_matches().filter(title__icontains=term)
        if filters.get("kind") in dict(Article.CONTENT_KIND_CHOICES):
            kind = filters["kind"]
            teams, players = teams.filter(kind=kind), players.filter(team__kind=kind)
            tournaments, matches = tournaments.filter(kind=kind), matches.filter(kind=kind)
        if filters.get("discipline"):
            discipline = filters["discipline"]
            teams, players = teams.filter(discipline=discipline), players.filter(team__discipline=discipline)
            tournaments, matches = tournaments.filter(discipline=discipline), matches.filter(discipline=discipline)
        start = (page - 1) * 20
        window = slice(start, start + 20)
        return {
            "articles": list(articles.values("title", "slug")[window]),
            "teams": list(teams.order_by("name", "pk").values("name", "slug")[window]),
            "players": list(players.order_by("name", "pk").values("name", "slug")[window]),
            "tournaments": list(tournaments.order_by("-start_date", "pk").values("name", "slug")[window]),
            "matches": list(matches.order_by("-start_datetime", "pk").values("title", "id")[window]),
            "page": page,
        }

    return versioned("search", (term, filters, page), 300, compute)
