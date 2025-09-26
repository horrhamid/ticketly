from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    CommentViewSet,
    EmailTokenObtainPairView,
    MeView,
    RegisterView,
    TicketViewSet,
)

router = DefaultRouter(trailing_slash=True)
router.register(r"tickets", TicketViewSet, basename="ticket")

comment_view = CommentViewSet.as_view({"get": "list", "post": "create"})

urlpatterns = [
    path("auth/register", RegisterView.as_view(), name="auth-register"),
    path("auth/login", EmailTokenObtainPairView.as_view(), name="auth-login"),
    path("auth/refresh", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/me", MeView.as_view(), name="auth-me"),
    path("", include(router.urls)),
    path("tickets/<uuid:ticket_pk>/comments", comment_view, name="ticket-comments"),
]
