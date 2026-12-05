"""Export the SRS appendix contract using the actual Django resource metadata."""
import json
import os
from pathlib import Path

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kz_arena.settings")
django.setup()

from articles.models import Article
from api.resources import RESOURCES

ROOT = Path(__file__).resolve().parents[1]
INTEGER = {"type": "integer", "format": "int64", "minimum": 1}
TEXT = {"type": "string"}
BOOLEAN = {"type": "boolean"}
FILTERS = ("kind", "discipline", "category", "tag")
REF = "#/components/schemas/"


def obj(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required)}


def array(item):
    return {"type": "array", "items": item}


def ref(name):
    return {"$ref": REF + name}


def envelope(schema):
    return obj({"ok": {"type": "boolean", "enum": [True]}, "data": schema}, ("ok", "data"))


def list_of(schema):
    return obj({"items": array(schema)}, ("items",))


def content(schema):
    return {"application/json": {"schema": schema}}


def field_schema(model, name):
    field = model._meta.get_field(name)
    if field.is_relation:
        shape = dict(INTEGER)
    elif field.get_internal_type() in ("PositiveIntegerField", "IntegerField"):
        shape = {"type": "integer", "minimum": 0}
    elif field.get_internal_type() == "BooleanField":
        shape = dict(BOOLEAN)
    else:
        shape = dict(TEXT)
        if field.get_internal_type() in ("DateField", "DateTimeField"):
            shape["format"] = "date-time" if field.get_internal_type() == "DateTimeField" else "date"
        if field.max_length is not None:
            shape["maxLength"] = field.max_length
        if field.choices:
            shape["enum"] = [value for value, _ in field.choices]
            if field.blank:
                shape["enum"].append("")
    if field.null:
        shape["nullable"] = True
    return shape


schemas = {"Error": obj({
    "ok": {"type": "boolean", "enum": [False]},
    "error": obj({"code": TEXT, "message": TEXT, "details": {"type": "object"}}, ("code", "message", "details")),
}, ("ok", "error"))}
article_fields = {name: field_schema(Article, name) for name in (
    "title", "excerpt", "content", "kind", "discipline", "status", "is_featured"
)}
article_fields.update(category_slugs=array(TEXT), tag_slugs=array(TEXT), team_ids=array(INTEGER))
search_hit = obj({"title": TEXT, "slug": TEXT})
name_hit = obj({"name": TEXT, "slug": TEXT})
article_out = obj({
    **{k: article_fields[k] for k in ("title", "excerpt", "kind", "discipline", "status", "team_ids")},
    "id": INTEGER, "slug": TEXT, "views_count": {"type": "integer", "minimum": 0},
    "published_at": {"type": "string", "format": "date-time", "nullable": True},
    "author": obj({"username": TEXT, "public_name": TEXT}),
    "categories": array(name_hit), "tags": array(name_hit), "cover_url": {"type": "string", "nullable": True},
})
schemas["Article"] = article_out
schemas["ArticleDetail"] = obj({
    **article_out["properties"], "content": TEXT,
    "assets": array(obj({"file_url": {"type": "string", "nullable": True}, "caption": TEXT})),
})
schemas["ArticleList"] = obj({"items": array(ref("Article")), "pagination": obj({
    key: {"type": "integer"} for key in ("page", "page_size", "total", "pages")
})})
schemas["Search"] = obj({
    "articles": array(search_hit), "teams": array(name_hit), "players": array(name_hit),
    "tournaments": array(name_hit), "matches": array(obj({"id": INTEGER, "title": TEXT})),
    "page": INTEGER,
})
for name, spec in RESOURCES.items():
    shapes = {field: field_schema(spec.model, field) for field in spec.fields}
    if name == "comments":
        shapes["is_approved"] = BOOLEAN
    if spec.owner:
        shapes[spec.owner] = INTEGER
    schemas[name] = obj({"id": INTEGER, **shapes})
schemas["TeamListItem"] = obj({
    **{k: schemas["teams"]["properties"][k] for k in ("id", "name", "slug", "kind", "discipline", "country")},
    "logo_url": {"type": "string", "nullable": True}, "players_count": {"type": "integer"},
})
schemas["TournamentListItem"] = obj({
    **{k: schemas["tournaments"]["properties"][k] for k in ("id", "name", "slug", "kind", "discipline", "start_date", "end_date", "location")},
    "matches_count": {"type": "integer"},
})


def request_body(name, method):
    if name in ("auth/register", "auth/login"):
        required = ["username", "password"] if name.endswith("login") else ["username", "email", "password1", "password2"]
        fields = {key: dict(TEXT, format="password") if "password" in key else TEXT for key in required}
        if name.endswith("register"):
            fields["display_name"] = TEXT
        return obj(fields, required)
    if name == "role":
        return obj({"role": {"type": "string", "enum": ["user", "editor", "admin"]}}, ("role",))
    if name == "result":
        return obj({"score_home": {"type": "integer", "minimum": 0}, "score_away": {"type": "integer", "minimum": 0}}, ("score_home", "score_away"))
    if name == "articles":
        return obj(article_fields, ("title", "content", "kind") if method == "POST" else ())
    if name not in RESOURCES:
        return None
    spec = RESOURCES[name]
    fields = {k: field_schema(spec.model, k) for k in spec.fields}
    required = []
    if method == "POST":
        for key in spec.fields:
            field = spec.model._meta.get_field(key)
            if not field.blank and not field.has_default():
                required.append(key)
    if name == "users" and method == "POST":
        fields["password"] = {"type": "string", "format": "password", "minLength": 8}
        required = ["username", "email", "password"]
    if name == "profiles" and method == "POST":
        fields["user"] = dict(INTEGER, description="Целевой пользователь. Поле доступно Admin.")
    if name == "comments" and method == "PUT":
        return {"oneOf": [
            obj({"is_approved": BOOLEAN}, ("is_approved",)),
            obj({"text": fields["text"]}, ("text",)),
        ]}
    if name == "match-results":
        fields.pop("winner")
        required = ["match", "score_a", "score_b"] if method == "POST" else []
    return obj(fields, required)


def response_schema(name, method, collection):
    if method == "DELETE":
        return obj({"deleted": BOOLEAN}, ("deleted",))
    if name.startswith("auth/"):
        return obj({"id": INTEGER, "username": TEXT}, ("id", "username"))
    if name == "role":
        return obj({"id": INTEGER, "role": TEXT}, ("id", "role"))
    if name in {"articles", "publish"}:
        if method == "GET":
            return ref("ArticleList" if collection else "ArticleDetail")
        return ref("Article")
    if name == "search":
        return ref("Search")
    if name == "result":
        return ref("match-results")
    if name == "feed":
        return list_of(ref("Article"))
    if method == "GET" and collection:
        return list_of(ref({"teams": "TeamListItem", "tournaments": "TournamentListItem"}.get(name, name)))
    return ref(name)


def operation(method, path, role, name, collection, parameter):
    success = "201" if method == "POST" and name != "auth/login" and name != "publish" else "200"
    errors = {"400": "Ошибка валидации", "401": "Нет сессии или отклонён вход",
              "403": "Недостаточно прав или неверный CSRF", "404": "Объект не найден",
              "429": "Лимит входа или публикации комментариев"}
    possible = {"404"} if not collection else set()
    if method != "GET" or name in {"search", "articles"}:
        possible.add("400")
    if role != "public" or method != "GET":
        possible.update(("401", "403"))
    if name in {"auth/login", "comments"} and method == "POST":
        possible.add("429")
    op = {"summary": f"{method} {path}", "x-word-path": path, "x-role": role,
          "security": [] if role == "public" else [{"session": []}],
          "responses": {success: {"description": "Успех", "content": content(envelope(response_schema(name, method, collection)))},
                        **{code: {"description": errors[code], "content": content(ref("Error"))} for code in sorted(possible)}}}
    op["parameters"] = []
    if parameter:
        shape = TEXT if path.endswith("{slug}/") else INTEGER
        op["parameters"].append({
            "in": "path", "name": parameter, "required": True, "schema": shape,
            "description": "Slug статьи, включая кириллицу и числовые строки." if shape is TEXT else "Числовой id записи.",
        })
    if method != "GET":
        op["parameters"].append({"in": "header", "name": "X-CSRFToken", "required": True, "schema": TEXT})
    if method == "GET" and collection:
        query = ()
        if name == "search":
            query = ("q", *FILTERS, "page")
        if name == "articles":
            query = ("q", *FILTERS, "ordering", "page", "page_size")
        if name in ("teams", "tournaments"):
            query = ("kind", "discipline")
        for key in query:
            shape = INTEGER if key in ("page", "page_size") else TEXT
            if key == "ordering":
                shape = {"type": "string", "enum": ["new", "popular"]}
            op["parameters"].append({"in": "query", "name": key, "required": key == "q" and name == "search", "schema": shape})
    if method in {"POST", "PUT", "PATCH"} and (body := request_body(name, method)) is not None:
        op["requestBody"] = {"required": True, "content": content(body)}
    return op


def export():
    paths = {}
    rows = (ROOT / "docs/defense/api-matrix.tsv").read_text().splitlines()[1:]
    for row in rows:
        method, word_path = row.split("\t", 1)[0].split(" ", 1)
        path = word_path.removesuffix("?q=")
        name = path.split("/")[2]
        collection = "{" not in path
        if name == "auth":
            name = "/".join(path.strip("/").split("/")[1:])
        for suffix in ("role", "publish", "result"):
            if path.endswith("/" + suffix + "/"):
                name = suffix
        if name in RESOURCES:
            spec = RESOURCES[name]
            role = spec.read if method == "GET" else spec.write
        else:
            role = {"auth/register": "public", "auth/login": "public", "role": "admin",
                    "publish": "editor", "result": "editor", "feed": "own"}.get(
                        name, "public" if method == "GET" else "editor",
                    )
        if path in ("/api/articles/{id}/", "/api/articles/{slug}/"):
            # OpenAPI prohibits two structurally identical templates.
            path = "/api/articles/{identifier}/"
        parameter = path.split("{", 1)[1].split("}", 1)[0] if "{" in path else None
        paths.setdefault(path, {})[method.lower()] = operation(method, word_path, role, name, collection, parameter)
    assert sum(map(len, paths.values())) == 92
    return {
        "openapi": "3.0.3",
        "info": {"title": "KZ Arena SRS API", "version": "2.0",
                 "description": "GET /api/ выдаёт csrftoken. Передайте cookie, X-CSRFToken и HTTPS Referer при записи. Вход меняет CSRF-токен. own — свой объект, comment — автор изменяет текст, Editor модерирует."},
        "servers": [{"url": "https://localhost:18766"}], "paths": paths,
        "components": {"schemas": schemas, "securitySchemes": {"session": {"type": "apiKey", "in": "cookie", "name": "sessionid"}}},
    }


if __name__ == "__main__":
    destination = ROOT / "docs/openapi.json"
    destination.write_text(json.dumps(export(), ensure_ascii=False, indent=2) + "\n")
