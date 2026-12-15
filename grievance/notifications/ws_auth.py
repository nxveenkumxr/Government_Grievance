from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import AccessToken

User = get_user_model()


@database_sync_to_async
def _get_user_from_token(raw_token):
    try:
        validated = AccessToken(raw_token)
        user_id = validated.get("user_id")
        return User.objects.select_related("department").get(pk=user_id, is_active=True)
    except Exception:
        return AnonymousUser()


class JwtWebSocketMiddleware:
    """Authenticate Django Channels WebSocket connections using Bearer or query JWT."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        token = None
        query_str = scope.get("query_string", b"").decode("utf-8")
        params = parse_qs(query_str)
        if params.get("token"):
            token = params["token"][0]

        if not token:
            headers = dict(scope.get("headers", []))
            auth_header = headers.get(b"authorization", b"").decode("utf-8")
            if auth_header.lower().startswith("bearer "):
                token = auth_header.split(" ", 1)[1].strip()

        scope["user"] = await _get_user_from_token(token) if token else AnonymousUser()
        return await self.inner(scope, receive, send)
