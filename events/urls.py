from django.urls import path

from . import views

app_name = "events"

urlpatterns = [
    path("", views.home, name="home"),
    path("events/", views.event_list, name="list"),
    path("events/<int:pk>/", views.event_detail, name="detail"),
    path("events/<int:pk>/register/", views.register, name="register"),
    path("registrations/", views.my_registrations, name="my_registrations"),
    path("registrations/<int:pk>/confirmation/", views.confirmation, name="confirmation"),
    path("registrations/<int:pk>/cancel/", views.cancel, name="cancel"),
    path("dashboard/", views.dashboard, name="dashboard"),
]
