from django.db import connection

from articles.models import Article
from articles.search import match_articles

query = match_articles(Article.objects.filter(status="published"), "needle007", ranked=True)
print(query.values("slug", "title")[:20].explain(analyze=True, buffers=True))
with connection.cursor() as cursor:
    cursor.execute("SELECT indexdef FROM pg_indexes WHERE indexname = 'article_search_gin'")
    print(cursor.fetchone()[0])
