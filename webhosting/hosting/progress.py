import re

from django.urls import reverse
from django.utils import timezone

STAGES = (
    ("요청 접수", "호스팅 요청이 접수되었습니다.", "created_at"),
    ("내부 처리 서버 전달", "내부 처리 서버가 요청을 접수했습니다.", "submitted_at"),
    ("LXC 생성 및 배포", "컨테이너 생성과 웹사이트 배포가 완료되었습니다.", "deployed_at"),
    ("도메인 발급", "접속 도메인이 발급되었습니다.", "completed_at"),
)

COMPLETED_STEPS = {"pending": 1, "submitted": 2, "creating": 2, "deployed": 3, "completed": 4}
STATUS_MESSAGES = {
    "pending": "요청이 접수되어 내부 처리 서버 전달을 기다리고 있습니다.",
    "submitted": "내부 처리 서버에서 요청을 접수했습니다.",
    "creating": "LXC 컨테이너 생성 및 웹사이트 배포를 진행하고 있습니다.",
    "deployed": "웹사이트 배포가 완료되어 도메인 발급을 기다리고 있습니다.",
    "completed": "웹사이트가 생성되었습니다.",
    "failed": "호스팅 생성에 실패했습니다.",
}
WAITING_MESSAGES = (
    "",
    "내부 처리 서버 전달을 기다리고 있습니다.",
    "컨테이너 생성 및 사이트 배포를 기다리고 있습니다.",
    "도메인 발급을 기다리고 있습니다.",
)

FILTERS = (
    ("all", "전체"),
    ("pending", "대기 중"),
    ("active", "진행 중"),
    ("completed", "생성 완료"),
    ("failed", "생성 실패"),
)

FILTER_STATES = {
    "pending": ("pending",),
    "active": ("submitted", "creating", "deployed"),
    "completed": ("completed",),
    "failed": ("failed",),
}

# 메인 색상, 보조 색상 RGB값
COLOR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")
DOMAIN_PATTERN = re.compile(r"(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")

# 디자인 종류에 따른 출력 메시지
DESIGN_CONTENT = {
    "basic": ("WELCOME", "환영합니다", "나만의 이야기를 담은 웹사이트입니다.", "자세히 보기 →", ("소개", "서비스", "연락처")),
    "business": ("BUSINESS", "믿을 수 있는 비즈니스 파트너", "회사와 서비스를 소개하고 새로운 고객을 만나세요.", "서비스 알아보기 →", ("회사 소개", "서비스 안내", "고객 문의")),
    "portfolio": ("SELECTED WORKS", "나의 작업을 소개합니다", "나만의 작품과 프로젝트를 한곳에서 만나보세요.", "작품 둘러보기 →", ("프로젝트 01", "프로젝트 02", "프로젝트 03")),
}

# 이전 신청 상세에서만 블로그형을 표시한다.
LEGACY_BLOG = ("JOURNAL", "일상과 새로운 이야기", "생각을 기록하고 관심 있는 이야기를 공유하세요.", "최근 글 보기 →", ("첫 번째 이야기", "두 번째 이야기", "세 번째 이야기"))

# Django 기준 시간대로 변환 후 'YYYY.mm.dd HH:MM' 형식 반환
def format_time(value):
    return timezone.localtime(value).strftime("%Y.%m.%d %H:%M") if value else ""


def completed_step_count(hosting):
    if hosting.status != "failed":
        return COMPLETED_STEPS.get(hosting.status, 1)
    if hosting.deployed_at:
        return 3
    if hosting.submitted_at or hosting.creating_at:
        return 2
    return 1


def status_snapshot(hosting):
    count = completed_step_count(hosting)
    steps = []
    for index, (title, done_text, time_field) in enumerate(STAGES, start=1):
        if index <= count:
            state, message = "done", done_text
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
    return {
        "status": hosting.status,
        "status_label": hosting.get_status_display(),
        "message": STATUS_MESSAGES.get(hosting.status, ""),
        "progress": count * 25,
        "completed_steps": count,
        "steps": steps,
        "domain": domain,
        "domain_url": "https://" + domain if domain else "",
        "completed_at": format_time(hosting.completed_at) if hosting.status == "completed" else "",
        "updated_at": format_time(hosting.updated_at),
        "failure_message": hosting.failure_message if hosting.status == "failed" else "",
        "terminal": hosting.status in ("completed", "failed"),
    }

# 필터링 구현
def filter_key(value):
    return value if value in dict(FILTERS) else "all"


def filter_requests(queryset, selected):
    return queryset.filter(status__in=FILTER_STATES[selected]) if selected in FILTER_STATES else queryset

# 호스팅 요청의 진행도 반환
def history_item(hosting):
    return {
        "id": str(hosting.id),
        "name": hosting.service_name,
        "subdomain": hosting.subdomain,
        "created_at": format_time(hosting.created_at),
        "status": hosting.status,
        "status_label": hosting.get_status_display(),
        "progress": completed_step_count(hosting) * 25,
        "url": reverse("hosting:status", kwargs={"request_id": hosting.id}),
    }


def valid_color(value, fallback):
    return value.upper() if COLOR_PATTERN.fullmatch(value or "") else fallback


def contrast_color(value):
    rgb = [int(value[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    luminance = sum(weight * component for weight, component in zip((0.2126, 0.7152, 0.0722), linear))
    return "#171321" if luminance > 0.179 else "#ffffff"


# 디자인 템플릿 미리보기
def design_preview(hosting):
    if hosting.site_type == "grav":
        return None
    template = hosting.template_id
    if hosting.site_type == "ai":
        template = "ai"
        category, title, description, action, cards = "", "", "", "", ()
    elif template == "blog":
        category, title, description, action, cards = LEGACY_BLOG
    else:
        template = template if template in DESIGN_CONTENT else "basic"
        category, title, description, action, cards = DESIGN_CONTENT[template]
    content = hosting.content or {}
    sections = content.get("sections", [{"title": card, "body": ""} for card in cards])
    primary = valid_color(hosting.primary_color, "#2563EB")
    secondary = valid_color(hosting.secondary_color, "#F1F5F9")
    background = valid_color(hosting.background_color, "#FFFFFF")
    return {
        "template": template, "category": category, "title": content.get("headline", title),
        "description": content.get("description", description), "action": action, "sections": sections,
        "primary": primary, "secondary": secondary,
        "background": background, "on_background": contrast_color(background),
        "phone": content.get("phone", ""),
        "body": content.get("body", ""),
        "on_primary": contrast_color(primary), "on_secondary": contrast_color(secondary),
    }
