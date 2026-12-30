"""
URL configuration for Error2Expert project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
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
from django.urls import path, include
from django.views.generic import RedirectView
from django.contrib.auth.decorators import login_required
from django.views.static import serve
from django.views.i18n import set_language
from django.conf import settings

urlpatterns = [
    path('admin/', admin.site.urls),

    path('i18n/setlang/', set_language, name='set_language'),

    path("accounts/", include("apps.user_admin.urls")),
   # Module 2 - temporarily disabled
   path("customers/", include("apps.customer.urls")),

    # Module 6 - temporarily disabled
    # path("notifications/", include("apps.notifications.urls")),

    path(
        "",
        RedirectView.as_view(
            pattern_name="user_admin:login",
            permanent=False
        ),
        name="home"
    ),

    path("", include("apps.customer.api_urls")),
]
# Only authenticated users can request uploaded shop-logo files in LAN mode.
urlpatterns += [
    path(
        "media/shop/logo/<path:path>",
        login_required(serve),
        {"document_root": settings.MEDIA_ROOT / "shop" / "logo"},
        name="shop_logo_media",
    ),
]
