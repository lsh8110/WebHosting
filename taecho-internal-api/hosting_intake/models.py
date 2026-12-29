from django.db import models


class HostingRequest(models.Model):
    SITE_TYPES = [("template", "지정 템플릿"), ("grav", "Grav")]

    site_type = models.CharField(max_length=12, choices=SITE_TYPES, default="template")
    content = models.JSONField(default=dict, blank=True)

    request_id = models.UUIDField(primary_key=True, editable=False)
    service_name = models.CharField(max_length=100)
    subdomain = models.CharField(max_length=63)
    web_server = models.CharField(max_length=10, choices=[("nginx", "Nginx"), ("apache", "Apache")])
    template_id = models.CharField(max_length=20, blank=True, choices=[
        ("basic", "기본형"), ("business", "기업형"),
        ("portfolio", "포트폴리오형"),
    ])
    primary_color = models.CharField(max_length=7, blank=True)
    secondary_color = models.CharField(max_length=7, blank=True)
    background_color = models.CharField(max_length=7, blank=True)
    status = models.CharField(max_length=20, default="pending_approval")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
