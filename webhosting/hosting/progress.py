import re

from django.urls import reverse
from django.utils import timezone

STAGES = (
    ("내부 처리 서버 전달", "내부 처리 서버가 요청을 접수했습니다.", "submitted_at"),
    ("관리자 승인", "관리자가 호스팅 요청을 승인했습니다.", "approved_at"),
    ("LXC 생성", "LXC 컨테이너 생성이 완료되었습니다.", "deployed_at"),
    ("도메인 발급", "접속 도메인이 발급되었습니다.", "completed_at"),
)

COMPLETED_STEPS = {"pending": 0, "submitted": 1, "approved": 2, "creating": 2, "deployed": 3, "completed": 4}
STATUS_MESSAGES = {
    "pending": "요청이 접수되어 내부 처리 서버 전달을 기다리고 있습니다.",
    "submitted": "내부 처리 서버에 요청을 전달했습니다. 관리자 승인을 기다리고 있습니다.",
    "approved": "관리자가 요청을 승인했습니다. LXC 생성을 기다리고 있습니다.",
    "creating": "LXC 컨테이너를 생성하고 있습니다.",
    "deployed": "LXC 생성이 완료되어 도메인 발급을 기다리고 있습니다.",
    "completed": "웹사이트가 생성되었습니다.",
    "failed": "호스팅 생성에 실패했습니다.",
    "deleting": "관리자가 호스팅을 삭제하고 있습니다.",
    "delete_failed": "호스팅 삭제에 실패했습니다.",
    "deleted": "호스팅 삭제가 완료되었습니다.",
}
WAITING_MESSAGES = (
    "내부 처리 서버 전달을 기다리고 있습니다.",
    "관리자 승인을 기다리고 있습니다.",
    "LXC 컨테이너 생성을 기다리고 있습니다.",
    "도메인 발급을 기다리고 있습니다.",
)

FILTERS = (
    ("all", "전체"),
    ("pending", "대기 중"),
    ("active", "진행 중"),
    ("completed", "생성 완료"),
    ("failed", "생성 실패"),
    ("deleted", "삭제 완료"),
)

FILTER_STATES = {
    "pending": ("pending",),
    "active": ("submitted", "approved", "creating", "deployed", "deleting"),
    "completed": ("completed",),
    "failed": ("failed", "delete_failed"),
    "deleted": ("deleted",),
}

DOMAIN_PATTERN = re.compile(r"(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")

# Django 기준 시간대로 변환 후 'YYYY.mm.dd HH:MM' 형식 반환
def format_time(value):
    return timezone.localtime(value).strftime("%Y.%m.%d %H:%M") if value else ""


def completed_step_count(hosting):
    if hosting.status in COMPLETED_STEPS:
        return COMPLETED_STEPS[hosting.status]
    if hosting.deletion_active and hosting.completed_at:
        return 4
    if hosting.deployed_at:
        return 3
    if hosting.approved_at or hosting.creating_at:
        return 2
    return 1 if hosting.submitted_at else 0


def status_label(hosting, count):
    if hosting.status == "failed" and count < 2:
        return "신청 처리 실패"
    return hosting.get_status_display()


def status_snapshot(hosting):
    count = completed_step_count(hosting)
    steps = []
    for index, (title, done_text, time_field) in enumerate(STAGES, start=1):
        if index <= count:
            state, message = "done", done_text
        elif hosting.deletion_active:
            state, message = "waiting", "삭제 요청 전에 완료되지 않은 단계입니다."
        elif index == count + 1:
            state = "failed" if hosting.status == "failed" else "current"
            message = "이 단계부터 완료 내역이 확인되지 않습니다." if state == "failed" else WAITING_MESSAGES[index - 1]
            if index == 3 and hosting.status == "creating":
                message = STATUS_MESSAGES["creating"]
        else:
            state, message = "waiting", WAITING_MESSAGES[index - 1]
        when = getattr(hosting, time_field, None) if state == "done" else None
        steps.append({"number": f"{index:02}", "title": title, "state": state, "message": message, "time": format_time(when)})

    domain = hosting.domain if hosting.status == "completed" and DOMAIN_PATTERN.fullmatch(hosting.domain or "") else ""
    message = STATUS_MESSAGES.get(hosting.status, "")
    if hosting.status == "failed" and count < 2:
        message = "호스팅 신청을 처리하지 못했습니다."
    return {
        "status": hosting.status,
        "status_label": status_label(hosting, count),
        "message": message,
        "progress": count * 25,
        "completed_steps": count,
        "steps": steps,
        "domain": domain,
        "domain_url": "https://" + domain if domain else "",
        "completed_at": format_time(hosting.completed_at) if hosting.status == "completed" else "",
        "updated_at": format_time(hosting.updated_at),
        "deletion_requested_at": format_time(hosting.deletion_requested_at),
        "deleted_at": format_time(hosting.deleted_at) if hosting.status == "deleted" else "",
        "deletion_active": hosting.deletion_active,
        "failure_message": hosting.failure_message if hosting.status in ("failed", "delete_failed") else "",
        "terminal": hosting.status in ("completed", "failed", "delete_failed", "deleted"),
    }

# 필터링 구현
def filter_key(value):
    return value if value in dict(FILTERS) else "all"


def filter_requests(queryset, selected):
    return queryset.filter(status__in=FILTER_STATES[selected]) if selected in FILTER_STATES else queryset

# 호스팅 요청의 진행도 반환
def history_item(hosting):
    count = completed_step_count(hosting)
    label = status_label(hosting, count)
    if not hosting.deletion_active and hosting.deletion_requested_at:
        label = "삭제 요청 접수"
    return {
        "id": str(hosting.id),
        "name": hosting.service_name,
        "subdomain": hosting.subdomain,
        "grav_admin_id": (hosting.grav_admin_id or "admin") if hosting.site_type == "grav" else "",
        "created_at": format_time(hosting.created_at),
        "status": hosting.status,
        "status_label": label,
        "deleted_at": format_time(hosting.deleted_at) if hosting.status == "deleted" else "",
        "deletion_active": hosting.deletion_active,
        "progress": count * 25,
        "url": reverse("hosting:status", kwargs={"request_id": hosting.id}),
    }
