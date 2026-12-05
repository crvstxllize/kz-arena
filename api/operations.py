from django.contrib.auth import login
from django.contrib.auth.models import User
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import transaction

from accounts.forms import LoginForm, RegisterForm
from accounts.roles import set_user_role
from accounts.views import _bump_login_failures, _clear_login_failures, _is_login_rate_limited
from articles.models import Article
from articles.services import personal_feed
from tournaments.results import record_result

from .resources import RESOURCES, authorize, error_for, serialize
from .utils import json_error, json_ok, parse_json_body
from .views import _method_not_allowed, _serialize_article


def form_errors(form):
    return json_error("validation_error", "Проверьте поля запроса.", status=400,
                      details={key: list(value) for key, value in form.errors.items()})


def authenticate(request, action):
    if request.method != "POST":
        return _method_not_allowed()
    payload, error = parse_json_body(request)
    if error:
        return error
    if any(not isinstance(value, str) for value in payload.values()):
        return json_error("validation_error", "Поля формы должны быть строками.", status=400)
    if action == "register":
        form = RegisterForm(payload)
        if not form.is_valid():
            return form_errors(form)
        with transaction.atomic():
            user = form.save()
    else:
        username = payload.get("username", "")
        if _is_login_rate_limited(request, username):
            return json_error("rate_limited", "Повторите попытку через 15 минут.", status=429)
        form = LoginForm(request, payload)
        if not form.is_valid():
            _bump_login_failures(request, username)
            return json_error("invalid_credentials", "Неверный логин или пароль.", status=401)
        user = form.get_user()
        _clear_login_failures(request, username)
    login(request, user)
    return json_ok({"id": user.pk, "username": user.username}, status=201 if action == "register" else 200)


def change_role(request, pk):
    if request.method != "PATCH":
        return _method_not_allowed()
    denied = authorize(request, "admin")
    if denied:
        return denied
    payload, error = parse_json_body(request)
    if error:
        return error
    role = payload.get("role")
    if role not in ("user", "editor", "admin"):
        return json_error("validation_error", "Неизвестная роль.", status=400)
    if request.user.pk == pk:
        return json_error("forbidden", "Нельзя менять собственную роль.", status=403)
    try:
        with transaction.atomic():
            user = User.objects.select_for_update().exclude(username="deleted_user").get(pk=pk, is_superuser=False)
            set_user_role(user, role)
        return json_ok({"id": pk, "role": role})
    except User.DoesNotExist as exc:
        return error_for(exc)


def publish(request, pk):
    if request.method != "POST":
        return _method_not_allowed()
    denied = authorize(request, "editor")
    if denied:
        return denied
    try:
        with transaction.atomic():
            item = Article.objects.select_for_update().get(pk=pk)
            item.status = Article.STATUS_PUBLISHED
            item.save(update_fields=["status", "published_at", "updated_at"])
        return json_ok(_serialize_article(item, request))
    except Article.DoesNotExist as exc:
        return error_for(exc)


def match_result(request, pk):
    if request.method != "PUT":
        return _method_not_allowed()
    denied = authorize(request, "editor")
    if denied:
        return denied
    payload, error = parse_json_body(request)
    if error:
        return error
    try:
        row = record_result(pk, payload.get("score_home"), payload.get("score_away"))
        return json_ok(serialize(RESOURCES["match-results"], row))
    except (ObjectDoesNotExist, ValidationError) as exc:
        return error_for(exc)


def feed(request):
    if request.method not in {"GET", "HEAD"}:
        return _method_not_allowed()
    denied = authorize(request, "own")
    if denied:
        return denied
    return json_ok({"items": [_serialize_article(row, request) for row in personal_feed(request.user)]})
