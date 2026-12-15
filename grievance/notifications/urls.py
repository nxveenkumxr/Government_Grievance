from django.urls import path
from . import views


urlpatterns = [

    path(
        "",
        views.notification_list,
        name="notifications"
    ),

    path(
        "mark-all-read/",
        views.mark_all_read,
        name="mark_all_read"
    ),

    path(
        "mark-read/<int:pk>/",
        views.mark_as_read,
        name="mark_as_read"
    ),


    path(
    "open/<int:pk>/",
    views.notification_detail,
    name="notification_detail"
    ),

]