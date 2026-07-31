from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),  # ← page principale
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('activate/<str:uidb64>/<str:token>/', views.activate_account, name='activate'),
    path('chart-data/', views.chart_data, name='chart_data'),
    path('detections/', views.detections_list, name='detections_list'),
    path('receive/', views.receive, name='receive_result'),
    path("api/set-mode/", views.set_mode, name="set_mode"),
    path('users/', views.users_list, name='users'), 
    path('api/stats/', views.api_stats, name='api_stats'),
    path('api/alerts/', views.api_alerts, name='api_alerts'),
]
