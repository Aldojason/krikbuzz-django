from django.urls import path

from match import views

urlpatterns = [
    path("api/health", views.health),
    path("api/auth/signup", views.signup),
    path("api/auth/login", views.login),
    path("api/auth/me", views.me),
    path("api/matches", views.matches),
    path("api/matches/<str:match_id>", views.snapshot),
    path("api/matches/<str:match_id>/balls", views.balls),
    path("api/matches/<str:match_id>/predictions", views.predict),
    path("api/matches/<str:match_id>/predictions/me", views.my_predictions),
    path("api/matches/<str:match_id>/leaderboard", views.leaderboard),
    path("api/matches/<str:match_id>/me", views.my_stats),
    path("api/matches/<str:match_id>/chat", views.chat),
    path("api/matches/<str:match_id>/ask", views.ask),
    path("api/matches/<str:match_id>/simulate", views.simulate),
    path("api/matches/<str:match_id>/push", views.push_subscribe),
    path("api/push/key", views.push_key),
]
