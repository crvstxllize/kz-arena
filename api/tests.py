import json
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from accounts.roles import set_user_role
from articles.models import Article
from comments.models import Comment
from interactions.models import Reaction
from teams.models import Team
from tournaments.models import Match, MatchResult

from .resources import RESOURCES

PASSWORD = "Srs2-test-passphrase!2026"


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AppendixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = User.objects.create_user("srs-editor", password=PASSWORD)
        cls.admin = User.objects.create_user("srs-admin", password=PASSWORD)
        cls.user = User.objects.create_user("srs-reader", password=PASSWORD)
        cls.other = User.objects.create_user("srs-other", password=PASSWORD)
        set_user_role(cls.editor, "editor")
        set_user_role(cls.admin, "admin")
        cls.home = Team.objects.create(name="SRS Home", kind="sport")
        cls.away = Team.objects.create(name="SRS Away", kind="sport")
        cls.article = Article.objects.create(
            title="Казахстан football", content="Проверочная статья", kind="sport",
            author=cls.editor, status="published",
        )
        cls.match = cls.make_match("SRS fixture")
        from taxonomy.models import Category, Tag
        cls.category = Category.objects.create(name="Fixture category")
        cls.tag = Tag.objects.create(name="Fixture tag")

    @classmethod
    def make_match(cls, title):
        return Match.objects.create(title=title, kind="sport", home_team=cls.home,
                                    away_team=cls.away, start_datetime=timezone.now() + timedelta(days=2))

    def setUp(self):
        self.covered = set()
        client_id = f"test-{uuid4().hex}"
        self.client_options = {"enforce_csrf_checks": True, "REMOTE_ADDR": client_id}
        self.sessions = {"public": Client(**self.client_options)}
        for label, user in (("editor", self.editor), ("admin", self.admin), ("own", self.user), ("other", self.other)):
            client = Client(**self.client_options)
            client.force_login(user)
            self.sessions[label] = client

    def hit(self, method, path, status, *, role="public", data=None, contract=None):
        client = self.sessions[role]
        if method != "GET" and "csrftoken" not in client.cookies:
            client.get("/api/")
        headers = {"HTTP_X_CSRFTOKEN": client.cookies["csrftoken"].value} if method != "GET" else {}
        result = client.generic(method, path, json.dumps(data or {}), content_type="application/json", **headers)
        self.assertEqual(result.status_code, status, (method, path, result.content[:550]))
        self.assertTrue(result["Content-Type"].startswith("application/json"))
        body = result.json()
        self.assertIs(body["ok"], status < 400)
        if status >= 400:
            self.assertEqual(set(body["error"]), {"code", "message", "details"})
        if contract:
            self.covered.add(f"{method} {contract}")
        return body.get("data")

    def test_all_92_contracts(self):
        hit = self.hit
        article = self.article
        payloads = {
            "users": {"username": "srs-created", "email": "new@example.test", "password": PASSWORD},
            "profiles": {"display_name": "Reader SRS"},
            "categories": {"name": "SRS category"},
            "tags": {"name": "SRS tag"},
            "teams": {"name": "SRS team", "kind": "sport"},
            "players": {"name": "SRS player", "team": self.home.pk},
            "tournaments": {"name": "SRS tournament", "kind": "sport", "start_date": "2026-12-21", "end_date": "2027-01-01"},
            "matches": {"title": "SRS match", "kind": "sport", "start_datetime": "2026-12-21T15:00:00Z", "home_team": self.home.pk, "away_team": self.away.pk},
            "match-results": {"match": self.match.pk, "score_a": 1, "score_b": 0},
            "comments": {"article": article.pk, "text": "SRS comment"},
            "reactions": {"article": article.pk, "type": "like"},
            "favorites": {"article": article.pk},
            "subscriptions": {"team": self.home.pk},
            "article-categories": {"article": article.pk, "category": self.category.pk},
            "article-tags": {"article": article.pk, "tag": self.tag.pk},
            "article-teams": {"article": article.pk, "team": self.home.pk},
        }
        updates = {
            "users": {"first_name": "Reader"}, "profiles": {"display_name": "Changed"},
            "categories": {"description": "Updated"}, "tags": {"name": "SRS tag edited"},
            "teams": {"city": "Almaty"}, "players": {"position": "Forward"},
            "tournaments": {"city": "Almaty"}, "matches": {"venue": "Arena"},
            "match-results": {"score_b": 2}, "comments": {"text": "SRS edited"},
            "reactions": {"type": "dislike"}, "favorites": {}, "subscriptions": {},
            "article-categories": {}, "article-tags": {}, "article-teams": {"team": self.away.pk},
        }
        for resource, spec in RESOURCES.items():
            with self.subTest(resource=resource):
                path = f"/api/{resource}/"
                detail = path + "{id}/"
                writer = {"comment": "own"}.get(spec.write, spec.write)
                hit("POST", path, 401, data=payloads[resource])
                if writer in {"editor", "admin"}:
                    hit("POST", path, 403, role="own", data=payloads[resource])
                created = hit("POST", path, 201, role=writer, data=payloads[resource], contract=path)
                pk = created["id"]
                self.assertTrue(spec.model.objects.filter(pk=pk).exists())
                address = path + f"{pk}/"
                if spec.owner and spec.read == "own":
                    hit("GET", address, 403, role="other")
                    hit("PUT", address, 403, role="other", data=updates[resource])
                    hit("DELETE", address, 403, role="other")
                if spec.read != "public":
                    hit("GET", path, 401)
                items = hit("GET", path, 200, role=spec.read, contract=path)["items"]
                self.assertIn(pk, [item["id"] for item in items])
                hit("GET", address, 200, role=spec.read, contract=detail)
                changed = hit("PUT", address, 200, role=writer, data=updates[resource], contract=detail)
                row = spec.model.objects.get(pk=pk)
                for field, value in updates[resource].items():
                    self.assertEqual(changed[field], value)
                    self.assertEqual(getattr(row, spec.model._meta.get_field(field).attname), value)
                self.assertTrue(hit("DELETE", address, 200, role=writer, contract=detail)["deleted"])
                self.assertFalse(spec.model.objects.filter(pk=pk).exists())
                hit("GET", address, 404, role=spec.read)

        base = "/api/articles/"
        hit("GET", base + "?kind=sport&q=Казахстан&page=1", 200, contract=base)
        hit("GET", base + article.slug + "/", 200, contract=base + "{slug}/")
        hit("GET", base + "missing/", 404)
        hit("GET", base + "?page=bad", 400)
        hit("POST", base, 400, role="editor", data={"title": [], "kind": []})
        hit("POST", base, 403, role="own")
        draft = hit("POST", base, 201, role="editor", data={
            "title": "12345678", "content": "Draft", "kind": "esport",
            "team_ids": [self.home.pk, self.away.pk],
        }, contract=base)
        pk = draft["id"]
        self.assertEqual(Article.objects.get(pk=pk).teams.count(), 2)
        hit("GET", base + "12345678/", 404)
        hit("PUT", base + f"{pk}/", 200, role="editor", data={"excerpt": "Edited"}, contract=base + "{id}/")
        self.assertEqual(Article.objects.get(pk=pk).excerpt, "Edited")
        registered = hit("POST", "/api/auth/register/", 201, data={
            "username": "srs-signup", "email": "srs-signup@example.test",
            "password1": PASSWORD, "password2": PASSWORD,
        }, contract="/api/auth/register/")
        self.assertTrue(User.objects.get(pk=registered["id"]).check_password(PASSWORD))
        self.sessions["public"] = Client(**self.client_options)
        hit("POST", "/api/auth/login/", 200, data={"username": "srs-reader", "password": PASSWORD}, contract="/api/auth/login/")
        self.sessions["public"] = Client(**self.client_options)
        hit("PATCH", f"/api/users/{self.other.pk}/role/", 403, role="own", data={"role": "editor"})
        hit("PATCH", f"/api/users/{self.other.pk}/role/", 200, role="admin", data={"role": "editor"}, contract="/api/users/{id}/role/")
        self.assertTrue(self.other.groups.filter(name="Editors").exists())
        hit("GET", "/api/search/?q=Казахстан", 200, contract="/api/search/?q=")
        hit("POST", f"{base}{pk}/publish/", 200, role="editor", contract=base + "{id}/publish/")
        hit("GET", base + "12345678/", 200)
        self.assertEqual(Article.objects.get(pk=pk).status, "published")
        hit("POST", "/api/subscriptions/", 201, role="own", data={"team": self.home.pk})
        hit("POST", "/api/subscriptions/", 201, role="own", data={"team": self.away.pk})
        feed = hit("GET", "/api/feed/", 200, role="own", contract="/api/feed/")
        self.assertEqual([item["id"] for item in feed["items"]], [pk])
        hit("PUT", f"/api/matches/{self.match.pk}/result/", 200, role="editor",
            data={"score_home": 4, "score_away": 3}, contract="/api/matches/{id}/result/")
        self.match.refresh_from_db()
        self.assertEqual((self.match.score_home, self.match.result.score_a), (4, 4))
        hit("DELETE", base + f"{pk}/", 200, role="editor", contract=base + "{id}/")
        self.assertFalse(Article.objects.filter(pk=pk).exists())
        self.assertEqual(hit("GET", "/api/feed/", 200, role="own")["items"], [])
        matrix = Path(__file__).resolve().parents[1] / "docs/defense/api-matrix.tsv"
        expected = {line.split("\t", 1)[0] for line in matrix.read_text().splitlines()[1:]}
        self.assertEqual(len(expected), 92)
        self.assertEqual(self.covered, expected)

    def test_limits_moderation_and_idempotence(self):
        hit = self.hit
        base = "/api/comments/"
        for index in range(5):
            row = hit("POST", base, 201, role="own", data={"text": f"Comment {index}", "article": self.article.pk})
        hit("POST", base, 429, role="own", data={"text": "Extra", "article": self.article.pk})
        path = base + f'{row["id"]}/'
        hit("PUT", path, 403, role="other", data={"is_approved": False})
        hit("PUT", path, 200, role="editor", data={"is_approved": False})
        self.assertFalse(Comment.objects.get(pk=row["id"]).is_approved)
        hit("GET", path, 404)
        for choice in ("like", "dislike", "dislike"):
            hit("POST", "/api/reactions/", 201, role="own", data={"article": self.article.pk, "type": choice})
        self.assertEqual(list(Reaction.objects.filter(user=self.user).values_list("type", flat=True)), ["dislike"])
        for index in range(5):
            hit("POST", "/api/auth/login/", 401, data={"username": "srs-reader", "password": "bad"})
        hit("POST", "/api/auth/login/", 429, data={"username": "srs-reader", "password": PASSWORD})

    def test_result_rolls_back_if_second_write_fails(self):
        from tournaments.results import record_result
        from django.db.models.query import QuerySet
        record_result(self.match.pk, 2, 1)
        with patch.object(QuerySet, "update_or_create", side_effect=RuntimeError("simulated write failure")):
            with self.assertRaises(RuntimeError):
                record_result(self.match.pk, 0, 3)
        self.match.refresh_from_db()
        result = MatchResult.objects.get(match=self.match)
        self.assertEqual((self.match.score_home, self.match.score_away, result.score_a, result.score_b), (2, 1, 2, 1))
