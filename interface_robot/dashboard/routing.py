from django.urls import path
from . import consumers

websocket_urlpatterns = [
    path("ws/video/", consumers.VideoConsumer.as_asgi()),
    path("ws/video_rpi/", consumers.VideoRpiConsumer.as_asgi()),
    path("ws/control/", consumers.ControlConsumer.as_asgi()),
]