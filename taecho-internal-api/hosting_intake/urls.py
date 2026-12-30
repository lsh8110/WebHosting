from django.urls import path

from .views import HostingDeletionRequestAPI, HostingRequestCreateAPI

urlpatterns = [
    path("requests/", HostingRequestCreateAPI.as_view(), name="hosting-request-create"),
    path("requests/<uuid:request_id>/deletion/", HostingDeletionRequestAPI.as_view(), name="hosting-deletion-request"),
]
