import uuid

from django.db import models


class HostingRequest(models.Model):
    SITE_TYPES = [("ai", "AI 제작"), ("grav", "Grav"), ("template", "지정 템플릿")]

    site_type = models.CharField(max_length=12, choices=SITE_TYPES, default="ai")
    content = models.JSONField(default=dict, blank=True)
    ai_options = models.JSONField(default=dict, blank=True)
    grav_admin_id = models.CharField(max_length=16, blank=True, default="")

    request_id = models.UUIDField(primary_key=True, editable=False)
    service_name = models.CharField(max_length=100)
    subdomain = models.CharField(max_length=63)
    web_server = models.CharField(max_length=10, default="nginx")
    # 기존 신청 데이터용 필드
    template_id = models.CharField(max_length=20, blank=True, choices=[
        ("basic", "기본형"), ("business", "기업형"),
        ("portfolio", "포트폴리오형"),
    ])
    primary_color = models.CharField(max_length=7, blank=True)
    secondary_color = models.CharField(max_length=7, blank=True)
    background_color = models.CharField(max_length=7, blank=True)
    status = models.CharField(max_length=20, default="pending_approval")
    deletion_requested_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class RequestImage(models.Model):
    """공개 URL 없이 요청 하나에 귀속되는 이미지 한 장."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.OneToOneField(HostingRequest, on_delete=models.CASCADE, related_name="image")
    media_type = models.CharField(max_length=16)
    data = models.BinaryField()
