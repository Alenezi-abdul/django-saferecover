from django.urls import path
from . import views

urlpatterns = [
    path("forgot/", views.forgot, name="saferecover_forgot"),
    path("reset/", views.reset, name="saferecover_reset"),
    path("cancel/", views.cancel, name="saferecover_cancel"),
]
