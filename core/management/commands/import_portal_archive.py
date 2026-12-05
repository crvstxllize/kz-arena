"""Install the editorial archive without rebuilding the database or resetting accounts."""
import json
import logging
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from accounts.models import Profile
from accounts.roles import set_user_role
from articles.models import Article, MediaAsset
from comments.models import Comment
from core.data.portal import catalog, media
from interactions.models import Favorite, Reaction
from taxonomy.models import Category, Tag
from teams.models import Player, Team
from tournaments.catalog import legacy_tournaments
from tournaments.models import Match, Tournament

DATA = Path(catalog.__file__).parent
DOMAIN = "archive.kz-arena.test"


def stamp(day, hour=13):
    return datetime.fromisoformat(day).replace(hour=hour, tzinfo=timezone.utc)


def local_credentials():
    directory = Path(os.environ.get("PORTAL_CREDENTIAL_DIR", settings.BASE_DIR / ".private"))
    directory.mkdir(mode=0o700, exist_ok=True)
    path = directory / "portal-accounts.json"
    if not path.exists():
        values = {login: secrets.token_urlsafe(24) for group in catalog.ACCOUNTS.values()
                  for login, _, _ in group}
        with NamedTemporaryFile("w", dir=directory, delete=False) as file:
            json.dump(values, file)
            tmp = Path(file.name)
        try:
            # Publish only the complete file. Concurrent imports use the same passwords.
            try:
                os.link(tmp, path)
            except FileExistsError:
                pass
        finally:
            tmp.unlink()
    return json.loads(path.read_text())


def accounts(passwords):
    users = {}
    model = get_user_model()
    for role, group in catalog.ACCOUNTS.items():
        users[role] = []
        for login, first, last in group:
            email = f"{login}@{DOMAIN}"
            user = model.objects.filter(username=login).first()
            if user:
                if user.email != email or user.is_superuser:
                    raise CommandError(f"Существующая учётная запись с таким логином: {login}")
            else:
                user = model.objects.create_user(login, email, passwords[login], first_name=first,
                                                 last_name=last, date_joined=stamp("2023-03-01"))
                set_user_role(user, role)
                Profile.objects.update_or_create(user=user, defaults={"display_name": f"{first} {last}"})
            users[role].append(user)
    return users


def activity(article, story, index, readers):
    # Stable per-story reader order mixes interests without creating duplicate reactions.
    start = (index * 3) % len(readers)
    order = readers[start:] + readers[:start]
    by_login = {user.username: user for user in readers}
    for j, item in enumerate(story["comments"]):
        when = article.published_at + timedelta(hours=2+j*4, minutes=13+index)
        author, text = by_login[item["reader"]], item["text"]
        comment = Comment.objects.filter(article=article, user__in=readers, created_at=when).first()
        if not comment:
            comment = Comment.objects.create(article=article, user=author, text=text)
            Comment.objects.filter(pk=comment.pk).update(created_at=when)
        elif comment.user_id != author.pk or comment.text != text:
            Comment.objects.filter(pk=comment.pk).update(user=author, text=text)
    for j, user in enumerate(order[:(3, 7, 4, 8, 5, 2)[index % 6]]):
        when = article.published_at + timedelta(minutes=31+j*23+index)
        kind = Reaction.TYPE_DISLIKE if (index+j*3) % 11 == 0 else Reaction.TYPE_LIKE
        row, created = Reaction.objects.get_or_create(user=user, article=article, defaults={"type": kind})
        if created:
            Reaction.objects.filter(pk=row.pk).update(created_at=when)
        if (index+j) % 3 == 0:
            row, created = Favorite.objects.get_or_create(user=user, article=article)
            if created:
                Favorite.objects.filter(pk=row.pk).update(created_at=when+timedelta(minutes=7))


def article_content(story):
    sources = [story["source"], *story.get("additional_sources", [])]
    label = "Источник" if len(sources) == 1 else "Источники"
    credits = f"{label}: " + "\n".join(sources)
    if story.get("photo_available", True):
        credits += f'\nТематическая фотография: https://www.pexels.com/photo/{story["photo"]}/'
    return "\n\n".join([*story["paragraphs"], credits])


def articles(stories, users, covers, teams):
    editors = {user.username: user for user in users["editor"]}
    for index, story in enumerate(stories):
        key = story["key"]
        esports = story["discipline"] == "cs2"
        article, _ = Article.objects.update_or_create(
            slug=catalog.LEGACY_ARTICLES.get(key, f"arena-archive-{key}"),
            defaults=dict(title=story["title"], excerpt=story["lead"], content=article_content(story),
                          status="published", published_at=stamp(story["date"], 20),
                          kind="esport" if esports else "sport", discipline=story["discipline"],
                          author=editors[story["editor"]], is_featured=key == "chelsea",
                          cover=covers[key]))
        article.categories.add(Category.objects.get_or_create(name="Киберспорт" if esports else "Спорт")[0])
        article.tags.add(Tag.objects.get_or_create(name=story["tag"])[0])
        if covers[key]:
            MediaAsset.objects.update_or_create(article=article, file=covers[key], defaults={
                "caption": "Тематическая фотография из коллекции Pexels. Ссылка на оригинал приведена под материалом."})
        # These archive stories explicitly name one of the catalog teams.
        links = {"chelsea": "Astana", "celtic": "Kairat", "madrid": "Kairat"}
        if key in links:
            article.teams.add(teams[links[key]])
        activity(article, story, index, users["user"])


def clubs():
    result = {}
    for slug, (name, city, discipline, sheet, offset, description, source) in catalog.CLUBS.items():
        art_key = slug.removeprefix("arena-")
        if slug in ("Astana", "Kairat"):
            filename = "astana.jpg" if slug == "Astana" else "kairat-almaty.jpg"
            art = settings.BASE_DIR / "static/teams/logos" / filename
        else:
            art = media.ART / (("barys" if slug == "golden-barys" else art_key) + ".png")
        existing = Team.objects.filter(slug=slug).first() or Team.objects.filter(name=name).first()
        if existing and existing.slug != slug:
            existing.slug = slug
            existing.save(update_fields=["slug"])
        team, _ = Team.objects.update_or_create(slug=slug, defaults=dict(
            name=name, city=city, description=description, discipline=discipline,
            country="Россия" if slug == "golden-barys" else "Казахстан",
            kind="esport" if discipline in {"cs2", "dota2"} else "sport", source_url=source,
            is_active=True, is_example=not source, logo=media.crest(slug, art)))
        # The old verified-roster importer stamped its source and verification date.
        # Retire those memberships while retaining the player records and their files.
        former_feed = {
            "Astana": "https://www.transfermarkt.com/", "Kairat": "https://www.transfermarkt.com/",
            "novaq": "https://liquipedia.net/counterstrike/", "golden-barys": "https://escorenews.com/en/dota-2/player/",
        }.get(slug)
        if former_feed:
            team.players.filter(last_verified_at__lt=stamp("2026-12-05", 0), source_url__startswith=former_feed).update(team=None)
        names = catalog.ROSTERS[slug].splitlines()
        photos = media.portraits(sheet, range(offset, offset+len(names)), slug)
        for i, (person, photo) in enumerate(zip(names, photos)):
            Player.objects.update_or_create(slug=f"arena-cast-{slug.lower()}-{i+1:02d}", defaults={
                "team": team, "name": person, "position": catalog.POSITIONS[discipline][i],
                "photo": photo, "bio": "Авторский персонаж иллюстрированного состава KZ Arena."})
        result[slug] = team
    old = {
        "aktobe-rush": "Казахстанский CS2-коллектив.", "almaty-hoopers": "Баскетбольный клуб Алматы.",
        "altay-phoenix": "PUBG-команда восточного региона.", "astana-falcons": "Футбольный клуб из Астаны.",
        "karaganda-eagles": "Баскетбольная команда Караганды.", "nomad-fire": "PUBG-ростер с международным опытом.",
    }
    for slug, description in old.items():
        Team.objects.filter(slug=slug, description=description, logo=f"logos/{slug}.jpg").update(is_active=False)
    for slug, description in (("fc-aktobe", "Футбольный клуб для ручного управления матчами в KZ Arena."),
                              ("example-dota2-team", "Пример команды для демонстрации ручного управления матчами.")):
        Team.objects.filter(slug=slug, description=description, players__isnull=True).update(is_active=False)
    for slug, (name, country, city, discipline, lineup) in catalog.GUESTS.items():
        image = media.ART / (slug.removeprefix("guest-") + ".png")
        guest, _ = Team.objects.update_or_create(slug=slug, defaults=dict(
            name=name, country=country, city=city, discipline=discipline,
            kind="esport" if discipline in {"cs2", "dota2"} else "sport",
            logo=media.crest(slug, image), is_active=False, is_example=True))
        for number, person in enumerate(lineup):
            Player.objects.update_or_create(slug=f"arena-cast-{slug}-{number+1:02d}", defaults={
                "team": guest, "name": person, "position": catalog.POSITIONS[discipline][number]})
        result[slug] = guest
    return result


def tournaments(teams):
    for key, name, city, venue, discipline, description, rounds in catalog.SERIES:
        slug = "arena-series-" + key
        media.crest(slug, media.ART / f"{key}.png")
        sport = discipline not in {"cs2", "dota2"}
        tour, _ = Tournament.objects.update_or_create(slug=slug, defaults=dict(
            name=name, city=city, venue=venue, description=description, kind="sport" if sport else "esport",
            discipline=discipline, start_date=date.fromisoformat(rounds[0][0]),
            end_date=date.fromisoformat(rounds[-1][0]), is_example=True))
        for day, home_key, away_key, score in rounds:
            home, away = teams[home_key], teams[away_key]
            match, _ = Match.objects.update_or_create(tournament=tour, start_datetime=stamp(day, 14),
                defaults=dict(home_team=home, away_team=away, title=f"{home.name} — {away.name}",
                              status="finished" if score else "upcoming", score_home=score[0] if score else None,
                              score_away=score[1] if score else None, city=city, venue=venue, is_example=True))
            media.fixture_badge(match)
        tour.refresh_status()
        tour.matches_count = tour.matches.count()
        tour.save(update_fields=["status", "matches_count"])
    for sample in legacy_tournaments().filter(name__endswith=" (пример)"):
        Tournament.objects.filter(pk=sample.pk).update(name=sample.name.removesuffix(" (пример)"))


class Command(BaseCommand):
    help = "Загрузить редакционный архив, иллюстрированные составы и календарь KZ Arena."

    def add_arguments(self, parser):
        parser.add_argument("--offline", action="store_true", help="Use bundled placeholders if archive photos are unavailable.")
        parser.add_argument("--photo-cache", type=Path, default=settings.BASE_DIR / ".private/photo-cache")

    def handle(self, *args, **options):
        logging.getLogger("PIL").setLevel(logging.WARNING)
        stories = json.loads((DATA / "stories.json").read_text())
        covers = {}
        for story in stories:
            filename = f"{media.ROOT}/photos/{story['photo']}.png"
            article_cover = settings.MEDIA_ROOT / filename
            if options["offline"] and not article_cover.is_file():
                story["photo_available"] = False
                covers[story["key"]] = None
            else:
                covers[story["key"]] = media.prepare_cover(story, options["photo_cache"])
        passwords = local_credentials()
        with transaction.atomic():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ["kz-arena:portal-archive"])
            users = accounts(passwords)
            teams = clubs()
            articles(stories, users, covers, teams)
            tournaments(teams)
        self.stdout.write(f"Архив готов. Публикаций: {len(stories)}, команд: {len(catalog.CLUBS)}, турниров: {len(catalog.SERIES)}.")
