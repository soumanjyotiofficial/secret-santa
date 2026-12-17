from django.urls import path

from .views import thread

urlpatterns = [
    path("<int:pk>/<str:role>/", thread, name="chat_thread"),
]
