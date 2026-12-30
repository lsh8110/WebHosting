import json
import logging

from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, connections, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .customer_db_sync import CustomerRequestMissing, CustomerStatusConflict, sync_customer_status
from .images import validate_image
from .models import HostingRequest, RequestImage
from .permissions import InternalTokenPermission
from .serializers import HostingRequestSerializer

logger = logging.getLogger(__name__)


class HostingDeletionRequestAPI(APIView):
    authentication_classes = []
    permission_classes = [InternalTokenPermission]

    def post(self, request, request_id):
        if request.headers.get("Idempotency-Key") != f"delete:{request_id}":
            return Response({"detail": "Invalid Idempotency-Key"}, status=400)

        with transaction.atomic():
            hosting = get_object_or_404(HostingRequest.objects.select_for_update(), pk=request_id)
            created = hosting.deletion_requested_at is None
            if created:
                hosting.deletion_requested_at = timezone.now()
                hosting.save(update_fields=["deletion_requested_at", "updated_at"])

        logger.info("Deletion request %s %s", request_id, "received" if created else "already received")
        return Response(
            {"request_id": str(request_id), "deletion_requested_at": hosting.deletion_requested_at.isoformat()},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class HostingRequestCreateAPI(APIView):
    authentication_classes = []
    permission_classes = [InternalTokenPermission]
    parser_classes = [JSONParser, MultiPartParser]

    def post(self, request):
        payload = request.data
        upload = None
        if request.content_type.startswith("multipart/form-data"):
            if set(payload) != {"payload", "image_file"} or len(payload.getlist("payload")) != 1:
                raise ParseError("payload와 이미지 파일 한 장을 함께 보내 주세요.")
            upload = request.FILES.get("image_file")
            if upload is None or len(payload.getlist("image_file")) != 1:
                raise ParseError("이미지 파일 한 장이 필요합니다.")
            try:
                payload = json.loads(payload["payload"])
            except (json.JSONDecodeError, RecursionError) as exc:
                raise ParseError("올바른 JSON 형식이 필요합니다.") from exc

        serializer = HostingRequestSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        request_id = data.pop("request_id")
        image_id = data.pop("image_id")
        if request.headers.get("Idempotency-Key") != str(request_id):
            return Response({"detail": "Invalid Idempotency-Key"}, status=status.HTTP_400_BAD_REQUEST)
        if (image_id is None) != (upload is None):
            raise ParseError("이미지 파일과 image_id는 함께 보내 주세요.")
        try:
            image = validate_image(upload) if upload else None
        except ValidationError as exc:
            return Response({"image_file": exc.messages}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            hosting, created = HostingRequest.objects.select_for_update().get_or_create(
                request_id=request_id, defaults=data
            )
            if created and image:
                try:
                    RequestImage.objects.create(id=image_id, request=hosting, **image)
                except IntegrityError:
                    transaction.set_rollback(True)
                    return Response({"detail": "Conflicting image ID"}, status=status.HTTP_409_CONFLICT)
            if not created:
                saved = RequestImage.objects.filter(request=hosting).first()
                if (
                    any(getattr(hosting, field) != value for field, value in data.items())
                    or (saved.id if saved else None) != image_id
                    or (saved and (saved.media_type != image["media_type"] or saved.data != image["data"]))
                ):
                    return Response({"detail": "Conflicting request data"}, status=status.HTTP_409_CONFLICT)

        # 고객 DB 연결이 구성된 환경에서는 재전송으로 상태 동기화도 재시도할 수 있다.
        if "customer" in connections:
            try:
                sync_customer_status(request_id, "submitted")
            except (CustomerRequestMissing, CustomerStatusConflict):
                return Response({"detail": "Customer request cannot be synchronized."}, status=409)
            except DatabaseError:
                logger.exception("Customer status update failed for request %s", request_id)
                return Response({"detail": "Customer database temporarily unavailable."}, status=503)

        logger.info("Hosting request %s %s", request_id, "received" if created else "already received")
        return Response(
            {"request_id": str(hosting.request_id), "status": hosting.status},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
