from uuid import uuid4

from django.conf import settings
from django.db import transaction
from django.db.models import F

from core.cache import invalidate
from core.models import FlushedViewBatch

from .models import Article

LIVE_KEY = "kz-arena:article-views:live"
BATCH_PREFIX = "kz-arena:article-views:batch:"
ROTATE = """
if redis.call('EXISTS', KEYS[1]) == 1 then
    redis.call('RENAME', KEYS[1], KEYS[2])
end
"""


def redis_client():
    from redis import Redis

    return Redis.from_url(settings.REDIS_URL, socket_timeout=0.3, socket_connect_timeout=0.2)


def record_view(article):
    if settings.REDIS_URL:
        from redis.exceptions import RedisError

        try:
            redis_client().hincrby(LIVE_KEY, article.pk, 1)
            article.views_count += 1
            return
        except RedisError:
            pass
    Article.objects.filter(pk=article.pk).update(views_count=F("views_count") + 1)
    article.refresh_from_db(fields=["views_count"])


def flush_views():
    redis = redis_client()
    redis.eval(ROTATE, 2, LIVE_KEY, BATCH_PREFIX + str(uuid4()))
    total = 0
    for key in redis.scan_iter(match=BATCH_PREFIX + "*"):
        counters = redis.hgetall(key)
        if not counters:
            continue
        token = key.decode()[len(BATCH_PREFIX):]
        with transaction.atomic():
            _, created = FlushedViewBatch.objects.get_or_create(token=token)
            if created:
                for article_id, hits in sorted(counters.items(), key=lambda entry: int(entry[0])):
                    Article.objects.filter(pk=int(article_id)).update(views_count=F("views_count") + int(hits))
                    total += int(hits)
                invalidate("articles")
        redis.delete(key)
    return total
