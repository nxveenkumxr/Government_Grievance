import os

from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "grivance.settings")

django_asgi_app = get_asgi_application()

from notifications.routing import websocket_urlpatterns  # noqa: E402
from notifications.ws_auth import JwtWebSocketMiddleware  # noqa: E402

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": JwtWebSocketMiddleware(URLRouter(websocket_urlpatterns)),
})
