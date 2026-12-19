"""
URL configuration for Trunemo.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from events.views import signup

from .views import about, health, home, profile
from .legal import document

urlpatterns = [
    path('healthz/', health, name='health'),
    path('i18n/', include('django.conf.urls.i18n')),
    path('', home, name='home'),
    path('about/', about, name='about'),
    path('terms/', document, name='terms'),
    path('accessibility/', document, {'kind': 'accessibility'}, name='accessibility'),
    path('accounts/signup/', signup, name='signup'),
    path('accounts/profile/', profile, name='profile'),
    path('accounts/login/', auth_views.LoginView.as_view(), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('events/', include('events.urls')),
    path('admin/', admin.site.urls),
]
