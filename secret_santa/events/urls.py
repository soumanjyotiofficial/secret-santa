from django.urls import path

from . import views

urlpatterns = [
    path("", views.my_events, name="my_events"),
    path("employee-list-template.csv", views.sample_employee_csv, name="sample_employee_csv"),
    path("<int:pk>/", views.event_detail, name="event_detail"),
    path("<int:pk>/members/<int:mid>/remove/", views.member_remove, name="member_remove"),
    path("<int:pk>/draw/", views.event_draw, name="event_draw"),
    path("<int:pk>/reset/", views.event_reset, name="event_reset"),
    path("<int:pk>/delete/", views.event_delete, name="event_delete"),
    path("<int:pk>/me/", views.member_page, name="member_page"),
    path("<int:pk>/me/reveal/", views.member_reveal, name="member_reveal"),
]
