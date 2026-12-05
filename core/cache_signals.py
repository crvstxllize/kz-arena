from django.db.models.signals import m2m_changed, post_delete, post_save

from articles.models import Article, ArticleTeam, MediaAsset
from comments.models import Comment
from interactions.models import Subscription
from taxonomy.models import Category, Discipline, Tag
from teams.models import Player, Team
from tournaments.models import Match, Tournament

from .cache import invalidate


def invalidate_article(sender, **kwargs):
    invalidate("search", "feed", "articles")


def invalidate_article_content(sender, **kwargs):
    invalidate("articles")


def invalidate_catalog(sender, **kwargs):
    invalidate("search")


def invalidate_subscription(sender, instance, **kwargs):
    invalidate(f"feed:user:{instance.user_id}")


def invalidate_article_relation(sender, action, **kwargs):
    if action.startswith("post_"):
        invalidate_article(sender)


for model in (Article, Article.categories.through, Article.tags.through, ArticleTeam):
    post_save.connect(invalidate_article, sender=model)
    post_delete.connect(invalidate_article, sender=model)
for through in (Article.categories.through, Article.tags.through, ArticleTeam):
    m2m_changed.connect(invalidate_article_relation, sender=through)
for model in (Comment, MediaAsset, Category, Discipline, Tag):
    post_save.connect(invalidate_article_content, sender=model)
    post_delete.connect(invalidate_article_content, sender=model)
for model in (Category, Discipline, Tag, Player, Team, Match, Tournament):
    post_save.connect(invalidate_catalog, sender=model)
    post_delete.connect(invalidate_catalog, sender=model)
post_save.connect(invalidate_subscription, sender=Subscription)
post_delete.connect(invalidate_subscription, sender=Subscription)
