from itertools import chain

from django.utils import timezone
from django.shortcuts import render

from articles.models import Article
from tournaments.catalog import public_matches
from tournaments.models import Match

PUBLIC_NEWS_ORDERING = ("-published_at", "-created_at", "-id")


def home(request):
    published = (
        Article.objects.filter(status=Article.STATUS_PUBLISHED)
        .defer("content", "search_vector")
        .select_related("author")
        .prefetch_related("categories", "tags")
    )

    main_featured = (
        published.filter(is_featured=True).order_by(*PUBLIC_NEWS_ORDERING).first()
        or published.order_by(*PUBLIC_NEWS_ORDERING).first()
    )

    matches = public_matches().select_related("home_team", "away_team", "tournament")
    upcoming = matches.filter(status=Match.STATUS_UPCOMING, start_datetime__gte=timezone.now())
    recent = matches.filter(status=Match.STATUS_FINISHED).order_by("-start_datetime", "-pk")
    match_items = []
    shown_teams = set()
    for match in chain(upcoming.order_by("start_datetime", "pk").iterator(), recent.iterator()):
        pair = (match.home_team_id, match.away_team_id)
        if shown_teams.intersection(pair):
            continue
        shown_teams.update(pair)
        match_items.append(match)
        if len(match_items) == 3:
            break

    latest_qs = published.order_by(*PUBLIC_NEWS_ORDERING)
    if main_featured:
        latest_qs = latest_qs.exclude(pk=main_featured.pk)
    latest_news = latest_qs[:6]

    return render(
        request,
        "core/home.html",
        {
            "main_featured": main_featured,
            "match_items": match_items,
            "latest_news": latest_news,
            "page_title": "Главная",
            "page_description": "KZ Arena: новости спорта и киберспорта Казахстана.",
            "breadcrumbs": [],
        },
    )


def about(request):
    return render(
        request,
        "core/about.html",
        {
            "page_title": "О проекте",
            "page_description": "Что такое KZ Arena и для кого мы его создаем.",
            "breadcrumbs": [
                {"label": "Главная", "url": "core:home"},
                {"label": "О проекте", "url": None},
            ],
        },
    )


def custom_404(request, exception):
    return render(request, "core/404.html", status=404)


def custom_500(request):
    return render(request, "core/500.html", status=500)


def search(request):
    from articles.search import global_results

    q = request.GET.get("q", "").strip()
    results = global_results(q.casefold(), {}, 1) if 2 <= len(q) <= 200 else None
    return render(request, "core/search.html", {"page_title": "Поиск", "query": q, "results": results})
