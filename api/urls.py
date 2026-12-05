from django.urls import path

from . import operations, views
from .resources import RESOURCES, resource_view

app_name = "api"

urlpatterns = [
    path("", views.api_root, name="root"),
    path("auth/register/", operations.authenticate, {"action": "register"}),
    path("auth/login/", operations.authenticate, {"action": "login"}),
    path("users/<int:pk>/role/", operations.change_role),
    path("matches/<int:pk>/result/", operations.match_result),
    path("articles/", views.articles_collection, name="articles_collection"),
    path("articles/<int:pk>/publish/", operations.publish),
    path("articles/<str:identifier>/", views.article_path, name="article_detail"),
    path("search/", views.global_search, name="search"),
    path("feed/", operations.feed),
]

for resource in RESOURCES:
    collection = {"teams": views.teams_list, "tournaments": views.tournaments_list}.get(resource, resource_view)
    urlpatterns += [
        path(f"{resource}/", collection, {"resource": resource}, name=f"{resource}_list"),
        path(f"{resource}/<int:pk>/", resource_view, {"resource": resource}),
    ]
