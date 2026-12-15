from django.urls import path
from . import views

urlpatterns = [
    path("", views.officer_performance, name="officer_performance"),
]
