"""Legacy sample fixtures stay available for editing in the dashboard."""
from django.db.models import Q

from .models import Match, Tournament


def legacy_tournaments():
    examples = {
        "kz-premier-football-spring-primer": "Демонстрационный турнир для интерфейса футбольного календаря.",
        "kazakhstan-cup-primer": "Демонстрационный футбольный кубок для показа турниров в Dashboard и на витрине.",
        "kz-esports-league-cs2-primer": "Демонстрационный киберспортивный турнир по CS2.",
        "central-asia-dota-cup-primer": "Демонстрационный турнир по Dota 2 для витрины и фильтров.",
        "pubg-continental-series-kz-primer": "Демонстрационный турнир по PUBG для казахстанской витрины.",
        "kazakhstan-basketball-events-primer": "Демонстрационный турнир по баскетболу для показа finished-состояния.",
    }
    seeded = Q(slug="almaty-open", description="Теннисный турнир в Алматы (Almaty Arena).", matches__isnull=True)
    seeded |= Q(slug="astana-open-atp-250", description="Профессиональный теннисный турнир ATP 250 в столице Казахстана.", matches__isnull=True)
    for slug, description in examples.items():
        seeded |= Q(slug=slug, description=description, is_example=True)
    return Tournament.objects.filter(seeded)


def public_tournaments():
    return Tournament.objects.exclude(pk__in=legacy_tournaments().values("pk"))


def public_matches():
    sample = Q(tournament__in=legacy_tournaments(), is_example=True, title__in=(
        "FC Kairat vs FC Astana", "NOVAQ vs Aktobe Rush", "Golden Barys vs Example Dota2 Team"))
    sample |= Q(tournament=None, title="FC Astana vs FC Kairat", start_datetime__date="2025-03-02",
                score_home=1, score_away=1, venue="Astana Arena")
    sample |= Q(tournament=None, title="FC Kairat vs FC Aktobe", start_datetime__date="2025-02-22",
                score_home=2, score_away=0, venue="Kazakhstan")
    return Match.objects.exclude(sample)
