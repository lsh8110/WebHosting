import json
import os

import requests
from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import HostingRequest


def request_deletion(hosting):
    """관리자 API가 확인한 접수 시각만 고객 DB에 기록한다."""
    api_url = os.environ.get("INTERNAL_API_URL")
    api_token = os.environ.get("INTERNAL_API_TOKEN")
    if not api_url or not api_token:
        return False

    try:
        response = requests.post(
            f"{api_url.rstrip('/')}/{hosting.id}/deletion/",
            headers={
                "Authorization": f"Bearer {api_token}",
                "Idempotency-Key": f"delete:{hosting.id}",
            },
            timeout=5,
            allow_redirects=False,
        )
        if response.status_code not in (200, 201):
            return False
        receipt = response.json()
        if not isinstance(receipt, dict) or receipt.get("request_id") != str(hosting.id):
            return False
        received_at = parse_datetime(receipt["deletion_requested_at"])
        if not received_at or timezone.is_naive(received_at):
            return False
    except (requests.RequestException, KeyError, TypeError, ValueError):
        return False

    HostingRequest.objects.filter(
        id=hosting.id, user_id=hosting.user_id, deletion_requested_at__isnull=True,
    ).update(deletion_requested_at=received_at, updated_at=timezone.now())
    return True


def send_hosting_request(hosting, image=None):
    # 내부 서버 URL과 인증 토큰은 환경변수
    api_url = os.environ.get("INTERNAL_API_URL")
    api_token = os.environ.get("INTERNAL_API_TOKEN")

    if not api_url or not api_token:
        return False

    # 내부 서버에 보내는 페이로드
    payload = {
        "request_id": str(hosting.id),
        "service_name": hosting.service_name,
        "subdomain": hosting.subdomain,
        "web_server": hosting.web_server,
        "site_type": hosting.site_type,
        "content": hosting.content,
        "primary_color": hosting.primary_color,
        "secondary_color": hosting.secondary_color,
        "background_color": hosting.background_color,
    }

    if hosting.site_type == "ai":
        payload["ai_options"] = hosting.ai_options
        payload["image_id"] = str(image.id) if image else None
    else:
        payload["template_id"] = hosting.template_id

    # 파일은 JSON 메타데이터와 같은 요청에 포함해 별도 업로드가 남지 않도록 한다.
    body = {"json": payload}
    if image:
        body = {
            "data": {"payload": json.dumps(payload, ensure_ascii=False)},
            "files": {"image_file": ("image", image.data, image.media_type)},
        }

    try:
        # 내부 서버에 보내는 요청 및 응답
        response = requests.post(
            api_url,
            **body,
            headers={
                "Authorization": f"Bearer {api_token}",
                "Idempotency-Key": str(hosting.id),
            },
            timeout=5,
            allow_redirects=False,
        )

        # 성공 코드는 200, 201, 202
        if response.status_code not in (200, 201, 202):
            return False

    except requests.RequestException:
        return False

    # EC2에서는 내부 API만 고객 DB의 진행 상태를 갱신한다.
    if settings.EC2_DEPLOYMENT:
        return True

    now = timezone.now()
    HostingRequest.objects.filter(
        id=hosting.id,
        status="pending",
    ).update(status="submitted", submitted_at=now, updated_at=now)

    return True
