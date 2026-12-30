from django.contrib import admin

from .models import HostingRequest

# 호스팅 신청 모델을 관리자 페이지에 등록
@admin.register(HostingRequest)
class HostingRequestAdmin(admin.ModelAdmin):

    # 신청 목록 표시 항목
    list_display = (
        "service_name",
        "subdomain",
        "user",
        "web_server",
        "status",
        "created_at",
    )

    # 상태 및 사이트 유형별 필터링
    list_filter = (
        "status",
        "site_type",
    )

    # 서비스명 및 서브도메인 검색
    search_fields = (
        "service_name",
        "subdomain",
    )

    # 수정 불가 항목
    readonly_fields = (
        "id",
        "site_type",
        "grav_admin_id",
        "web_server",
        "template_id",
        "content",
        "ai_options",
        "status",
        "domain",
        "created_at",
        "updated_at",
        "submitted_at",
        "approved_at",
        "creating_at",
        "deployed_at",
        "completed_at",
        "deletion_requested_at",
        "deleted_at",
        "failure_message",
    )
