from django import template
from django.templatetags.static import static

from teams.assets import resolve_team_logo_asset
from django.core.files.storage import default_storage

register = template.Library()

TEAM_PLACEHOLDER_BY_DISCIPLINE = {
    "football": "placeholders/news/football.svg",
    "basketball": "placeholders/news/basketball.svg",
    "volleyball": "placeholders/news/default.svg",
    "boxing": "placeholders/news/default.svg",
    "wrestling": "placeholders/news/default.svg",
    "hockey": "placeholders/news/default.svg",
    "futsal": "placeholders/news/default.svg",
    "tennis": "placeholders/news/default.svg",
    "cs2": "placeholders/news/cs2.svg",
    "dota2": "placeholders/news/dota2.svg",
    "pubg": "placeholders/news/pubg.svg",
}


@register.filter(name="team_logo_url")
def team_logo_url(team):
    logo = getattr(team, "logo", None)
    if logo and getattr(logo, "name", ""):
        try:
            if logo.storage.exists(logo.name):
                return logo.url
        except Exception:
            pass

    if getattr(team, "is_example", False):
        discipline = getattr(team, "discipline", "") or ""
        return static(
            TEAM_PLACEHOLDER_BY_DISCIPLINE.get(discipline, "placeholders/news/default.svg")
        )

    mapped = resolve_team_logo_asset(getattr(team, "name", ""))
    if mapped:
        return static(mapped)
    return static("img/placeholder.svg")


@register.filter(name="player_photo_url")
def player_photo_url(player):
    photo = getattr(player, "photo", None)
    if photo and getattr(photo, "name", ""):
        try:
            if photo.storage.exists(photo.name):
                return photo.url
        except Exception:
            pass
    return static("placeholders/players/default.svg")


@register.filter
def tournament_crest(tournament):
    if tournament and tournament.slug.startswith("arena-series-"):
        path = f"portal-archive/crests/{tournament.slug}.png"
        if default_storage.exists(path):
            return default_storage.url(path)
    return ""


@register.filter
def fixture_crest(match):
    if match and match.tournament_id and match.tournament.slug.startswith("arena-series-"):
        path = f"portal-archive/fixtures/{match.pk}.png"
        if default_storage.exists(path):
            return default_storage.url(path)
    return ""
