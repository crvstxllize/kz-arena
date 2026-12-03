from django.utils import timezone
from django.shortcuts import render

from articles.models import Article
from tournaments.models import Match

PUBLIC_NEWS_ORDERING = ("-published_at", "-created_at", "-id")


def home(request):
    Article.sanitize_published_timestamps()
    published = (
        Article.objects.filter(status=Article.STATUS_PUBLISHED)
        .select_related("author")
        .prefetch_related("categories", "tags")
    )

    main_featured = (
        published.filter(is_featured=True).order_by(*PUBLIC_NEWS_ORDERING).first()
        or published.order_by(*PUBLIC_NEWS_ORDERING).first()
    )

    matches = Match.objects.select_related("home_team", "away_team", "tournament")
    upcoming = matches.filter(status=Match.STATUS_UPCOMING, start_datetime__gte=timezone.now())
    recent = matches.filter(status=Match.STATUS_FINISHED).order_by("-start_datetime", "-pk")
    match_items = list(upcoming.order_by("start_datetime", "pk")[:3])
    match_items.extend(recent[:3 - len(match_items)])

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
