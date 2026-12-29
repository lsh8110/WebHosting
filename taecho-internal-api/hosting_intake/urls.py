from django.urls import path

from .views import HostingRequestCreateAPI

urlpatterns = [path("requests/", HostingRequestCreateAPI.as_view(), name="hosting-request-create")]
