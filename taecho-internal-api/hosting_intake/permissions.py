import os
import secrets

from rest_framework.permissions import BasePermission


class InternalTokenPermission(BasePermission):
    def has_permission(self, request, view):
        token = os.environ.get("INTERNAL_API_TOKEN", "")
        authorization = request.headers.get("Authorization", "")
        return bool(token) and secrets.compare_digest(
            authorization.encode("utf-8"), f"Bearer {token}".encode("utf-8")
        )
