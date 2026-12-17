from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from events.views import accept_invite, event_create, join_organization, my_santa, purchase_gifts

from .views import home, login_page, logout_view, registration, view_corprate_database

urlpatterns = [
    # Secret on the live site: see ADMIN_URL in settings.py.
    path(settings.ADMIN_URL, admin.site.urls),
    path('', home, name='home'),
    path('register-your-company-for-secret-santa-this-cristmas/', registration, name='registration'),
    path('login-to-send-wish-to-your-secret-santa/', login_page, name='login_page'),
    path('logout/', logout_view, name='logout'),
    path('register-your-organization/', event_create, name='event_create'),
    path('join/', join_organization, name='join_organization'),
    path('purchase-gifts/', purchase_gifts, name='purchase_gifts'),
    path('secret-santa-check-my-company/', view_corprate_database, name='view_corprate_database'),
    path('my-secret-santa/', my_santa, name='my_santa'),
    path('invite/<str:uidb64>/<str:token>/', accept_invite, name='accept_invite'),
    path('events/', include('events.urls')),
    path('chat/', include('chat.urls')),
    path('account/', include('Account.urls')),
]
