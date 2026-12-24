import time

import jwt
from django.conf import settings
from django.contrib.auth.hashers import make_password
from rest_framework import authentication, exceptions, permissions

from .models import User


def sign_token(user):
    return jwt.encode({"sub": str(user.id), "exp": int(time.time()) + 7 * 86400}, settings.SECRET_KEY, algorithm="HS256")


def seed_admin():
    User.objects.update_or_create(email=settings.ADMIN_EMAIL, defaults={"role": "admin", "password": make_password(settings.ADMIN_PASSWORD)},
                                  create_defaults={"name": "Admin", "role": "admin", "password": make_password(settings.ADMIN_PASSWORD)})


class BearerAuthentication(authentication.BaseAuthentication):
    """The role is read from the database on every request, never trusted from the token."""

    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return None
        try:
            payload = jwt.decode(header[7:], settings.SECRET_KEY, algorithms=["HS256"])
            user = User.objects.get(id=int(payload["sub"]))
        except (jwt.PyJWTError, User.DoesNotExist, KeyError, ValueError):
            return None  # public endpoints still work; protected ones answer 401
        return user, None

    def authenticate_header(self, request):
        return "Bearer"


class IsFan(permissions.BasePermission):
    message = "Log in to continue"

    def has_permission(self, request, view):
        return request.user is not None


class IsAdmin(IsFan):
    def has_permission(self, request, view):
        if request.user is None:
            return False
        if request.user.role != "admin":
            raise exceptions.PermissionDenied("Not allowed")
        return True
