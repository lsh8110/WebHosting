import uuid

from django.db import models
from django.conf import settings
from django.core.validators import RegexValidator


class HostingRequest(models.Model):
    DELETION_STATES = {"deleting", "delete_failed", "deleted"}
    SITE_TYPES = [("ai", "AI 제작"), ("grav", "Grav"), ("template", "지정 템플릿")]

    site_type = models.CharField(max_length=12, choices=SITE_TYPES, default="ai")
    content = models.JSONField(default=dict, blank=True)
    ai_options = models.JSONField(default=dict, blank=True)
    grav_admin_id = models.CharField(max_length=16, blank=True, default="")

    # 기존 신청의 표시 이름을 보존한다.
    TEMPLATES = [
        ("basic", "기본형"),
        ("business", "기업형"),
        ("portfolio", "포트폴리오형"),
    ]

    STATUSES = [
        ("pending", "전달 대기"),
        ("submitted", "전달 완료"),
        ("approved", "승인 완료"),
        ("creating", "LXC 생성 중"),
        ("deployed", "LXC 생성 완료 · 도메인 대기"),
        ("completed", "생성 완료"),
        ("failed", "생성 실패"),
        ("deleting", "삭제 중"),
        ("delete_failed", "삭제 실패"),
        ("deleted", "삭제 완료"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
    )

    service_name = models.CharField(max_length=100)

    subdomain = models.CharField(
        max_length=63,
        unique=True,
        validators=[
            RegexValidator(
                r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$",
                "올바른 서브도메인을 입력하세요.",
            )
        ],
    )

    web_server = models.CharField(
        max_length=10,
        default="nginx",
    )

    template_id = models.CharField(
        max_length=20,
        choices=TEMPLATES,
        blank=True,
    )

    primary_color = models.CharField(
        max_length=7,
        blank=True,
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$")],
    )

    background_color = models.CharField(
        max_length=7,
        blank=True,
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$")],
    )

    secondary_color = models.CharField(
        max_length=7,
        blank=True,
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$")],
    )

    status = models.CharField(
        max_length=20,
        choices=STATUSES,
        default="pending",
    )

    domain = models.CharField(max_length=253, blank=True)

    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True, editable=False)
    creating_at = models.DateTimeField(null=True, blank=True)
    deployed_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    deletion_requested_at = models.DateTimeField(null=True, blank=True, editable=False)
    deleted_at = models.DateTimeField(null=True, blank=True, editable=False)
    failure_message = models.CharField(max_length=300, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def deletion_active(self):
        return self.status in self.DELETION_STATES


class RequestImage(models.Model):
    """공개 URL 없이 요청 하나에 귀속되는 이미지 한 장."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.OneToOneField(HostingRequest, on_delete=models.CASCADE, related_name="image")
    media_type = models.CharField(max_length=16)
    data = models.BinaryField()
