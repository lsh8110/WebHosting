import os

import requests
from django.conf import settings
from django.utils import timezone

from .models import HostingRequest


def send_hosting_request(hosting):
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
        "template_id": hosting.template_id,
        "primary_color": hosting.primary_color,
        "secondary_color": hosting.secondary_color,
        "background_color": hosting.background_color,
    }

    try:
        # 내부 서버에 보내는 요청 및 응답
        response = requests.post(
            api_url,
            json=payload,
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
