from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("events/", views.EventListView.as_view(), name="events"),
    path("events/<int:pk>/", views.EventDetailView.as_view(), name="event-detail"),
    path("register/", views.RegisterView.as_view(), name="register"),
    path("my-registrations/", views.MyRegistrationsView.as_view(), name="my-registrations"),
    path("cancel/<int:pk>/", views.CancelView.as_view(), name="cancel"),
    path("health/", views.HealthView.as_view(), name="health"),
]
