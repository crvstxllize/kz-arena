from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from accounts.roles import set_user_role
from articles.models import Article
from articles.search import global_results
from taxonomy.models import Discipline
from teams.models import Team


@override_settings(SECURE_SSL_REDIRECT=False, PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PublicationWorkflows(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = User.objects.create_user("demo-editor")
        cls.reader = User.objects.create_user("demo-reader")
        cls.admin = User.objects.create_user("demo-admin")
        set_user_role(cls.editor, "editor")
        set_user_role(cls.admin, "admin")
        cls.team = Team.objects.create(name="SRS club", kind="sport")
        cls.article = Article.objects.create(
            title="Астана тренировка", content="Зимний сбор", author=cls.editor,
            kind="sport", discipline="football", status="draft",
        )
        cls.article.teams.add(cls.team)

    def test_search_changes_after_publish_edit_and_unpublish(self):
        params = {"kind": "sport"}
        self.assertEqual(global_results("астана", params, 1)["articles"], [])
        with self.captureOnCommitCallbacks(execute=True):
            article = self.article
            article.status = "published"
            article.save()
        self.assertEqual(global_results("астана", params, 1)["articles"][0]["slug"], article.slug)
        with self.captureOnCommitCallbacks(execute=True):
            article.title = "Актау тренировка"
            article.save()
        self.assertEqual(global_results("астана", params, 1)["articles"], [])
        self.assertEqual(len(global_results("актау", params, 1)["articles"]), 1)
        with self.captureOnCommitCallbacks(execute=True):
            article.status = "draft"
            article.save()
        self.assertEqual(global_results("актау", params, 1)["articles"], [])

    def test_subscription_ui_is_idempotent_and_filters_feed(self):
        self.article.status = "published"
        self.article.save()
        self.client.force_login(self.reader)
        url = f"/teams/{self.team.slug}/subscription/"
        self.assertNotContains(self.client.get("/accounts/feed/"), self.article.title)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.post(url, {"subscribed": "1"}).status_code, 302)
            self.assertEqual(self.client.post(url, {"subscribed": "1"}).status_code, 302)
        self.assertEqual(self.reader.subscriptions.count(), 1)
        self.assertContains(self.client.get("/accounts/feed/"), self.article.title)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(url, {"subscribed": "0"})
        self.assertEqual(self.reader.subscriptions.count(), 0)
        self.assertNotContains(self.client.get("/accounts/feed/"), self.article.title)

    def test_staff_admin_can_add_discipline_and_filter_it(self):
        self.client.force_login(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post("/admin/taxonomy/discipline/add/",
                                        {"code": "chess", "name": "Шахматы", "is_active": True, "_save": "Save"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Discipline.objects.filter(code="chess").exists())
        self.client.force_login(self.editor)
        response = self.client.post("/dashboard/articles/create/", {
            "title": "Тестовая заметка о шахматах", "content": "Текст", "kind": "sport",
            "discipline": "chess", "teams": [self.team.pk],
        })
        self.assertEqual(response.status_code, 302)
        article = Article.objects.get(title="Тестовая заметка о шахматах")
        self.assertEqual(article.discipline, "chess")
        self.assertTrue(article.teams.filter(pk=self.team.pk).exists())
        article.status = "published"
        article.save()
        self.assertContains(self.client.get("/news/?kind=sport&discipline=chess"), article.title)
