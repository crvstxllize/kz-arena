"""Populate synthetic search data on a throwaway database."""
import os
import random

from datetime import timedelta

from django.contrib.auth.models import User
from django.db import connection
from django.utils import timezone

from articles.models import Article

if os.environ.get("ARENA_LOAD_FIXTURE") != "1":
    raise SystemExit("Set ARENA_LOAD_FIXTURE=1 only on a disposable test database.")
author, _ = User.objects.get_or_create(username="srs2-load-fixture", defaults={"is_active": False})
existing = set(Article.objects.filter(author=author).values_list("slug", flat=True))
rng = random.Random(20261206)
vocabulary = ("команда игрок победа турнир Казахстан Астана поле матч публикация словарь "
              "участник сезон финал болельщик этап стадион чемпионат состав итог показ новости "
              "practice athlete competition league result kazakhstan archive series rehearsal").split()
rows = []
now = timezone.now() - timedelta(days=3650)
for i in range(20000):
    key = f"srs2-volume-{i:05d}"
    lines = " ".join(rng.choices(vocabulary, k=900))
    if key not in existing:
        rows.append(Article(title=f"Материал нагрузочного стенда {i}", slug=key, author=author,
                            content=f"needle{i % 100:03d} {lines}", kind="sport" if i % 2 else "esport",
                            discipline="football" if i % 2 else "cs2", status="published", published_at=now))
    if len(rows) == 250:
        Article.objects.bulk_create(rows, batch_size=125)
        rows.clear()
if rows:
    Article.objects.bulk_create(rows, batch_size=125)
with connection.cursor() as cursor:
    cursor.execute("ANALYZE articles_article")
    cursor.execute("SELECT count(*), avg(octet_length(content))::int, pg_total_relation_size('articles_article') FROM articles_article")
    count, length, size = cursor.fetchone()
    print(f"articles={count} avg_content_bytes={length} table_bytes={size}")
from core.cache import invalidate
invalidate("search", "articles", "feed")
