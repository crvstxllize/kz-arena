from django.urls import path

from . import views

app_name = "teams"

urlpatterns = [
    path("", views.team_list, name="team_list"),
    path("players/<str:slug>/", views.player_detail, name="player_detail"),
    path("<str:slug>/subscription/", views.team_subscription, name="subscription"),
    path("<str:slug>/", views.team_detail, name="team_detail"),
]
