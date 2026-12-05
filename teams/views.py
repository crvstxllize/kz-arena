from taxonomy.registry import discipline_choices
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from articles.models import Article
from interactions.models import Subscription
from tournaments.catalog import public_matches
from tournaments.models import Match

from .models import Team

FEATURED_TEAM_KEYS = (
    ("астана", "astana", "fc-astana"),
    ("кайрат", "kairat", "fc-kairat", "kairat-almaty"),
    ("novaq",),
    ("golden-barys",),
)
def _normalize_team_key(value):
    return (value or "").strip().lower()


def _is_featured_team(team):
    team_keys = {_normalize_team_key(team.slug), _normalize_team_key(team.name)}
    for featured_keys in FEATURED_TEAM_KEYS:
        if team_keys.intersection({_normalize_team_key(item) for item in featured_keys}):
            return True
    return False


def _featured_team_rank(team):
    team_keys = {_normalize_team_key(team.slug), _normalize_team_key(team.name)}
    for index, featured_keys in enumerate(FEATURED_TEAM_KEYS):
        if team_keys.intersection({_normalize_team_key(item) for item in featured_keys}):
            return index
    return len(FEATURED_TEAM_KEYS)


def _decorate_team(team):
    team.display_name = team.name
    team.illustrated_roster = any(player.slug.startswith("arena-cast-") for player in team.players.all())
    return team


def _build_public_team_collection(queryset):
    teams = [team for team in queryset if team.players.all()]
    featured = sorted(
        [team for team in teams if _is_featured_team(team) and not team.is_example],
        key=lambda item: (_featured_team_rank(item), item.name.lower(), item.id),
    )
    featured_ids = {team.id for team in featured}
    remaining = sorted(
        [team for team in teams if team.id not in featured_ids],
        key=lambda item: (item.is_example, item.name.lower(), item.id),
    )

    decorated = [_decorate_team(team) for team in featured]
    decorated.extend(_decorate_team(team) for team in remaining)
    return decorated


def team_list(request):
    kind = request.GET.get("kind", "").strip()
    discipline = request.GET.get("discipline", "").strip()
    queryset = Team.objects.filter(is_active=True).prefetch_related("players").order_by("name")

    if kind in {Team.KIND_SPORT, Team.KIND_ESPORT}:
        queryset = queryset.filter(kind=kind)

    valid_disciplines = {choice[0] for choice in discipline_choices(Team.DISCIPLINE_CHOICES)}
    if discipline in valid_disciplines:
        queryset = queryset.filter(discipline=discipline)

    public_teams = _build_public_team_collection(queryset)
    paginator = Paginator(public_teams, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)

    return render(
        request,
        "teams/team_list.html",
        {
            "page_title": "Команды",
            "page_description": "Составы команд и ключевые показатели по сезону.",
            "page_obj": page_obj,
            "current_filters": {
                "kind": kind,
                "discipline": discipline,
            },
            "pagination_query": query_params.urlencode(),
            "discipline_choices": discipline_choices(Team.DISCIPLINE_CHOICES),
            "breadcrumbs": [
                {"label": "Главная", "url": "core:home"},
                {"label": "Команды", "url": None},
            ],
        },
    )


def team_detail(request, slug):
    team = get_object_or_404(Team.objects.prefetch_related("players"), slug=slug, is_active=True)
    _decorate_team(team)
    now = timezone.now()
    team_name = (team.name or "").strip()

    upcoming_matches = (
        public_matches().filter(
            Q(status=Match.STATUS_UPCOMING),
            Q(start_datetime__gte=now),
            Q(home_team=team)
            | Q(away_team=team)
            | Q(home_team__name__iexact=team_name)
            | Q(away_team__name__iexact=team_name),
        )
        .select_related("home_team", "away_team", "tournament")
        .order_by("start_datetime")[:5]
    )

    related_articles = (
        Article.objects.filter(
            status=Article.STATUS_PUBLISHED,
            teams=team,
        )
        .defer("content", "search_vector")
        .select_related("author")
        .prefetch_related("categories", "tags")
        .order_by("-published_at")[:4]
    )

    return render(
        request,
        "teams/team_detail.html",
        {
            "team": team,
            "subscribed": request.user.is_authenticated and Subscription.objects.filter(user=request.user, team=team).exists(),
            "upcoming_matches": upcoming_matches,
            "related_articles": related_articles,
            "page_title": team.name,
            "page_description": team.description or team.name,
            "breadcrumbs": [
                {"label": "Главная", "url": "core:home"},
                {"label": "Команды", "url": "teams:team_list"},
                {"label": team.name, "url": None},
            ],
        },
    )

@login_required
@require_POST
@transaction.atomic
def team_subscription(request, slug):
    team = get_object_or_404(Team, slug=slug, is_active=True)
    User.objects.select_for_update().get(pk=request.user.pk)
    subscriptions = Subscription.objects.filter(user=request.user, team=team)
    if request.POST.get("subscribed") == "1":
        if not subscriptions.exists():
            Subscription.objects.create(user=request.user, team=team)
    else:
        subscriptions.delete()
    return redirect("teams:team_detail", slug=team.slug)


def player_detail(request, slug):
    from .models import Player

    player = get_object_or_404(Player.objects.select_related("team"), slug=slug, team__is_active=True)
    return render(request, "teams/player_detail.html", {"player": player, "page_title": player.name})
