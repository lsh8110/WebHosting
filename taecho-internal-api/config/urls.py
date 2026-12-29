from django.urls import include, path

urlpatterns = [path("api/hosting/", include("hosting_intake.urls"))]
