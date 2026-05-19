from datetime import datetime
from django.urls import path
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from app import views


urlpatterns = [
    path('', views.home, name='home'), # головна сторінка з асинхронним завантаженням даних
    
    path('github/demo/', views.github_demo, name='github_demo'), # повільний варіант, який завантажує всі дані на сервері і передає в шаблон

    path('github/user/', views.github_user_api, name='github_user'), # ендпоінти для асинхронного завантаження даних по частинах
    path('github/repos/', views.github_repos_api, name='github_repos'),
    path('github/starred/', views.github_starred_api, name='github_starred'),
    path('github/gists/', views.github_gists_api, name='github_gists'),
]