from django.urls import path

from . import views

app_name = "hosting"

urlpatterns = [
    path("hosting/history/", views.hosting_history, name="history"),
    path("hosting/history/data/", views.hosting_history_data, name="history_data"),
    path("hosting/status/<uuid:request_id>/data/", views.hosting_status_data, name="status_data"),
    path("hosting/status/<uuid:request_id>/image/", views.request_image, name="image"),
    path("hosting/status/<uuid:request_id>/deletion/", views.hosting_deletion_request, name="deletion_request"),
    path("hosting/status/<uuid:request_id>/grav-login/", views.grav_login, name="grav_login"),
    path("hosting/status/<uuid:request_id>/grav-login/confirm/", views.grav_login,
         {"confirm": True}, name="grav_login_confirm"),
    path("", views.index, name="index"),

    path("accounts/signup/", views.signup, name="signup"),

    path(
        "hosting/request/",
        views.hosting_request,
        name="request",
    ),

    path(
        "hosting/status/<uuid:request_id>/",
        views.hosting_status,
        name="status",
    ),
]
