import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import HostingRequest
from .permissions import InternalTokenPermission
from .serializers import HostingRequestSerializer

logger = logging.getLogger(__name__)


class HostingRequestCreateAPI(APIView):
    authentication_classes = []
    permission_classes = [InternalTokenPermission]

    def post(self, request):
        serializer = HostingRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = dict(serializer.validated_data)
        request_id = data.pop("request_id")
        if request.headers.get("Idempotency-Key") != str(request_id):
            return Response({"detail": "Invalid Idempotency-Key"}, status=status.HTTP_400_BAD_REQUEST)

        # The primary key enforces uniqueness even during concurrent requests.
        hosting, created = HostingRequest.objects.get_or_create(request_id=request_id, defaults=data)
        if any(getattr(hosting, field) != value for field, value in data.items()):
            return Response({"detail": "Conflicting request data"}, status=status.HTTP_409_CONFLICT)

        logger.info("Hosting request %s %s", request_id, "received" if created else "already received")
        return Response(
            {"request_id": str(hosting.request_id), "status": hosting.status},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
