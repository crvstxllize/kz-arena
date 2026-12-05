"""CRUD resources in the SRS appendix. Mutations run inside one transaction."""
from dataclasses import dataclass
from functools import partial

from django.contrib.auth.models import User
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.forms import modelform_factory

from accounts.forms import RegisterForm
from accounts.models import Profile
from accounts.roles import can_edit_articles, is_admin
from articles.models import Article, ArticleTeam
from comments.models import Comment
from interactions.models import Favorite, Reaction, Subscription
from taxonomy.models import Category, Tag
from teams.models import Player, Team
from tournaments.catalog import public_matches, public_tournaments
from tournaments.models import Match, MatchResult, Tournament
from tournaments.results import record_result, remove_result

from .utils import json_error, json_ok, parse_json_body
from .views import _method_not_allowed


@dataclass(frozen=True)
class Resource:
    model: type
    fields: tuple
    read: str
    write: str
    owner: str = ""
    key: tuple = ()


RESOURCES = {
    "users": Resource(User, ("username", "email", "first_name", "last_name", "is_active"), "admin", "admin"),
    "profiles": Resource(Profile, ("display_name",), "own", "own", "user"),
    "categories": Resource(Category, ("name", "slug", "description"), "public", "admin"),
    "tags": Resource(Tag, ("name", "slug"), "public", "admin"),
    "teams": Resource(Team, ("name", "slug", "kind", "discipline", "country", "city", "description", "is_active", "is_example"), "public", "editor"),
    "players": Resource(Player, ("name", "slug", "team", "position", "bio"), "public", "editor"),
    "tournaments": Resource(Tournament, ("name", "slug", "kind", "discipline", "city", "venue", "location", "description", "start_date", "end_date", "status", "is_example"), "public", "editor"),
    "matches": Resource(Match, ("title", "tournament", "kind", "discipline", "status", "start_datetime", "venue", "city", "home_team", "away_team", "score_home", "score_away", "is_example"), "public", "editor"),
    "match-results": Resource(MatchResult, ("match", "score_a", "score_b", "winner"), "public", "editor"),
    "comments": Resource(Comment, ("article", "text"), "public", "comment", "user"),
    "reactions": Resource(Reaction, ("article", "type"), "own", "own", "user", ("article",)),
    "favorites": Resource(Favorite, ("article",), "own", "own", "user", ("article",)),
    "subscriptions": Resource(Subscription, ("team", "category"), "own", "own", "user", ("team", "category")),
    "article-categories": Resource(Article.categories.through, ("article", "category"), "editor", "editor"),
    "article-tags": Resource(Article.tags.through, ("article", "tag"), "editor", "editor"),
    "article-teams": Resource(ArticleTeam, ("article", "team"), "editor", "editor"),
}


def authorize(request, role):
    user = request.user
    if role == "public":
        return None
    if not user.is_authenticated:
        return json_error("unauthenticated", "Войдите в аккаунт.", status=401)
    if role == "editor" and not can_edit_articles(user) or role == "admin" and not is_admin(user):
        return json_error("forbidden", "Недостаточно прав.", status=403)
    return None


def queryset_for(spec, request):
    model = spec.model
    if model is User:
        return User.objects.exclude(is_superuser=True).exclude(username="deleted_user")
    if model is Profile:
        return Profile.objects.all()
    if request.method not in {"GET", "HEAD"}:
        return model.objects.all()
    if spec.read != "public" or can_edit_articles(request.user):
        return model.objects.all()
    if model is Team:
        return Team.objects.filter(is_active=True)
    if model is Player:
        return Player.objects.filter(team__is_active=True)
    if model is Tournament:
        return public_tournaments()
    if model is Match:
        return public_matches()
    if model is MatchResult:
        return MatchResult.objects.filter(match__in=public_matches())
    if model is Comment:
        return Comment.objects.filter(is_approved=True, article__status=Article.STATUS_PUBLISHED)
    return model.objects.all()


def serialize(spec, obj):
    data = {"id": obj.pk}
    for name in spec.fields:
        field = spec.model._meta.get_field(name)
        data[name] = getattr(obj, field.attname)
    if spec.owner:
        data[spec.owner] = getattr(obj, spec.owner + "_id")
    if isinstance(obj, Comment):
        data["is_approved"] = obj.is_approved
    return data


def field_defaults(spec, form, instance, payload):
    data = {}
    for name, field in form.base_fields.items():
        model_field = spec.model._meta.get_field(name)
        if name in payload:
            value = payload[name]
            if isinstance(value, (dict, list)):
                raise ValidationError({name: "Ожидается скалярное значение."})
            data[name] = value
        elif instance is not None:
            value = getattr(instance, model_field.attname)
            data[name] = value.strftime("%Y-%m-%dT%H:%M:%S%z") if model_field.get_internal_type() == "DateTimeField" else value
        elif model_field.has_default():
            data[name] = model_field.get_default()
    return data


def save_user(instance, payload):
    if instance is None:
        form = RegisterForm({**payload, "password1": payload.get("password"), "password2": payload.get("password")})
        if not form.is_valid():
            raise ValidationError({key: list(value) for key, value in form.errors.items()})
        return form.save()
    fields = RESOURCES["users"].fields
    form = modelform_factory(User, fields=fields)
    bound = form(field_defaults(RESOURCES["users"], form, instance, payload), instance=instance)
    if not bound.is_valid():
        raise ValidationError({key: list(value) for key, value in bound.errors.items()})
    email = bound.cleaned_data["email"]
    if email and User.objects.exclude(pk=instance.pk).filter(email__iexact=email).exists():
        raise ValidationError({"email": "Этот email уже используется."})
    return bound.save()


def save_result(instance, payload):
    match_id = payload.get("match", instance.match_id if instance else None)
    if type(match_id) is not int or not 0 < match_id < 2**63:
        raise ValidationError({"match": "Укажите числовой id матча."})
    if instance and match_id != instance.match_id:
        raise ValidationError({"match": "Матч существующего результата менять нельзя."})
    if "winner" in payload:
        raise ValidationError({"winner": "Победитель определяется по счёту."})
    return record_result(
        match_id, payload.get("score_a", instance.score_a if instance else None),
        payload.get("score_b", instance.score_b if instance else None), require_new=instance is None,
    )


def save_resource(spec, request, instance, payload):
    if spec.model is User:
        return save_user(instance, payload)
    if spec.model is MatchResult:
        return save_result(instance, payload)
    excluded = {"is_approved", spec.owner, "id"}
    if excluded.intersection(payload):
        if spec.owner != "user" or spec.model is not Profile or not is_admin(request.user) or set(payload).intersection(excluded) != {"user"} or instance:
            raise ValidationError("Поле владельца, id или модерации доступно только для чтения.")
    form = modelform_factory(spec.model, fields=spec.fields)
    defaults = field_defaults(spec, form, instance, payload)
    prior_article_id = getattr(instance, "article_id", None)
    bound = form(defaults, instance=instance)
    obj = bound.instance
    if spec.owner and instance is None:
        obj.user = request.user
        if spec.model is Profile and "user" in payload:
            obj.user = User.objects.get(pk=payload["user"])
    if not bound.is_valid():
        raise ValidationError({name: list(errors) for name, errors in bound.errors.items()})
    if spec.model in {Comment, Reaction, Favorite} and obj.article.status != Article.STATUS_PUBLISHED:
        raise ValidationError({"article": "Статья должна быть опубликована."})
    if spec.model is Comment and instance and "article" in payload and obj.article_id != prior_article_id:
        raise ValidationError({"article": "Статью комментария менять нельзя."})
    if spec.model is Profile and instance is None:
        existing = Profile.objects.select_for_update().filter(user=obj.user).first()
        if existing:
            if "display_name" in payload:
                existing.display_name = obj.display_name
                existing.save(update_fields=["display_name"])
            return existing
    if spec.key and instance is None:
        # The owner row serializes create/update for the user's interactions.
        User.objects.select_for_update().get(pk=request.user.pk)
        fields = {name: getattr(obj, name + "_id") for name in spec.key}
        existing = spec.model.objects.filter(user=request.user, **fields).first()
        if existing:
            if spec.model is Reaction and existing.type != obj.type:
                existing.type = obj.type
                existing.save(update_fields=["type"])
            return existing
    obj.full_clean()
    obj.save()
    return obj


def error_for(exc):
    if isinstance(exc, ObjectDoesNotExist):
        return json_error("not_found", "Запись не найдена.", status=404)
    if isinstance(exc, IntegrityError):
        return json_error("conflict", "Операция нарушает ограничение базы.", status=400)
    details = getattr(exc, "message_dict", None) or {"errors": exc.messages}
    return json_error("validation_error", "Проверьте поля запроса.", status=400, details=details)


def resource_view(request, resource, pk=None):
    spec = RESOURCES[resource]
    method = request.method
    read = method in {"GET", "HEAD"}
    if not read and method not in ({"POST"} if pk is None else {"PUT", "DELETE"}):
        return _method_not_allowed()
    denied = authorize(request, spec.read if read else spec.write)
    if denied:
        return denied
    try:
        with transaction.atomic():
            query = queryset_for(spec, request)
            if pk is not None:
                if not read and spec.model is not MatchResult:
                    query = query.select_for_update()
                obj = query.get(pk=pk)
                if spec.owner and obj.user_id != request.user.pk:
                    can_moderate = spec.model is Comment and can_edit_articles(request.user)
                    public_read = read and spec.read == "public"
                    admin_profile = spec.model is Profile and is_admin(request.user)
                    if not (can_moderate or public_read or admin_profile):
                        return json_error("forbidden", "Запись принадлежит другому пользователю.", status=403)
            elif read:
                if spec.owner and spec.read == "own" and not (spec.model is Profile and is_admin(request.user)):
                    query = query.filter(user=request.user)
                return json_ok({"items": [serialize(spec, item) for item in query.order_by("pk")]})
            else:
                obj = None

            if read:
                return json_ok(serialize(spec, obj))
            if method == "DELETE":
                if spec.model is MatchResult:
                    remove_result(obj.match_id)
                elif spec.model is User:
                    from dashboard.views import _delete_user_safely
                    if obj.pk == request.user.pk:
                        return json_error("forbidden", "Нельзя удалить себя.", status=403)
                    _delete_user_safely(obj)
                elif spec.model is Comment and obj.user_id != request.user.pk:
                    return json_error("forbidden", "Для чужого комментария используйте скрытие.", status=403)
                else:
                    obj.delete()
                return json_ok({"deleted": True})

            payload, error = parse_json_body(request)
            if error:
                return error
            if spec.model is Comment:
                if obj and "is_approved" in payload:
                    if not can_edit_articles(request.user):
                        return json_error("forbidden", "Скрывать комментарий может редактор.", status=403)
                    if set(payload) != {"is_approved"} or type(payload["is_approved"]) is not bool:
                        raise ValidationError("Для модерации передайте только is_approved: true/false.")
                    obj.is_approved = payload["is_approved"]
                    obj.save(update_fields=["is_approved"])
                    return json_ok(serialize(spec, obj))
                if obj and obj.user_id != request.user.pk:
                    return json_error("forbidden", "Можно изменить только свой текст.", status=403)
                if not obj:
                    from comments.views import comment_limit_reached
                    if comment_limit_reached(request.user):
                        return json_error("rate_limited", "Слишком много комментариев.", status=429)
            if spec.model is User and obj and obj.pk == request.user.pk and "is_active" in payload:
                return json_error("forbidden", "Нельзя блокировать себя.", status=403)
            obj = save_resource(spec, request, obj, payload)
            return json_ok(serialize(spec, obj), status=201 if method == "POST" else 200)
    except (ValidationError, IntegrityError, ObjectDoesNotExist) as exc:
        return error_for(exc)
