'''import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack

# On importe les routes depuis ton application dashboard
import dashboard.routing

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'robot_system.settings')

application = ProtocolTypeRouter({
    # Gestion du protocole HTTP standard
    "http": get_asgi_application(),
    
    # Gère le protocole WebSocket en pointant vers ton fichier routing.py
    "websocket": AuthMiddlewareStack(
        URLRouter(
            dashboard.routing.websocket_urlpatterns
        )
    ),
})'''
import os
from django.core.asgi import get_asgi_application

# 1. Définir la variable d'environnement des paramètres
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'robot_system.settings')

# 2. Initialiser l'application ASGI Django (indispensable AVANT toute autre importation Django/Channels)
django_asgi_app = get_asgi_application()

# 3. Importer Channels et vos routages SEULEMENT APRÈS l'initialisation de Django
from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
import dashboard.routing  # Vos fichiers contenant les consumers / modèles

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AuthMiddlewareStack(
        URLRouter(
            dashboard.routing.websocket_urlpatterns
        )
    ),
})
