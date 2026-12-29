import os

from django import forms

from .models import HostingRequest


class HostingRequestForm(forms.ModelForm):
    TEMPLATE_DETAILS = {
        "basic": "간결한 소개와 핵심 정보",
        "business": "기업 소개와 서비스 안내",
        "portfolio": "프로젝트와 작품 갤러리",
    }

    headline = forms.CharField(
        label="메인 제목", max_length=100, required=False,
        widget=forms.TextInput(attrs={"placeholder": "예: 일상을 기록하는 사진가입니다"}),
    )
    description = forms.CharField(
        label="소개글", max_length=600, required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "방문자에게 보여줄 소개글을 작성하세요."}),
    )

    phone = forms.RegexField(
        label="연락처", required=False, max_length=30,
        regex=r"\A\+?[0-9() .-]*[0-9][0-9() .-]*\Z",
        error_messages={"invalid": "숫자와 전화번호 구분 기호를 사용해 주세요."},
        widget=forms.TextInput(attrs={"type": "tel", "placeholder": "예: 02-123-4567"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial.setdefault("web_server", "nginx")
        self.initial.setdefault("template_id", "basic")
        self.initial.setdefault("background_color", "#FFFFFF")
        self.fields["site_type"].choices = HostingRequest.SITE_TYPES
        self.fields["web_server"].choices = [
            ("", "웹 서버를 선택하세요"),
            *HostingRequest.WEB_SERVERS,
        ]
        self.domain_suffix = os.environ.get("HOSTING_BASE_DOMAIN", "").strip().strip(".")
        self.domain_is_example = not self.domain_suffix
        if self.domain_is_example:
            self.domain_suffix = "example.com"

        for number in range(1, 4):
            self.fields[f"section_{number}_title"] = forms.CharField(
                label=f"섹션 {number} 제목", max_length=80, required=False,
                widget=forms.TextInput(attrs={"placeholder": "예: 주요 프로젝트"}),
            )
            self.fields[f"section_{number}_body"] = forms.CharField(
                label=f"섹션 {number} 본문", max_length=1000, required=False,
                widget=forms.Textarea(attrs={"rows": 3, "placeholder": "이 섹션에 표시할 내용을 입력하세요."}),
            )

        if self.is_bound and self.data.get("site_type") == "grav":
            # 숨겨진 입력값이 조작돼도 Grav 요청에 포함하지 않는다.
            for key in self.fields.keys() - {"site_type", "service_name", "subdomain"}:
                self.fields[key].disabled = True
                self.initial[key] = "nginx" if key == "web_server" else ""

        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = "form-select"
            elif not isinstance(field.widget, forms.RadioSelect):
                field.widget.attrs["class"] = "form-control"

    @property
    def section_fields(self):
        return [
            (self[f"section_{number}_title"], self[f"section_{number}_body"])
            for number in range(1, 4)
        ]

    @property
    def design_choices(self):
        return [
            (choice, self.TEMPLATE_DETAILS[choice.data["value"]])
            for choice in self["template_id"]
            if choice.data["value"] in self.TEMPLATE_DETAILS
        ]

    def clean(self):
        data = super().clean()
        if data.get("site_type") == "grav":
            self.instance.content = {}
            return data

        for field in ("template_id", "primary_color", "secondary_color", "background_color", "headline", "description"):
            if not data.get(field) and field not in self.errors:
                self.add_error(field, "필수 입력 항목입니다.")

        sections = []
        for number in range(1, 4):
            title_key = f"section_{number}_title"
            title = data.get(title_key, "")
            body = data.get(f"section_{number}_body", "")
            if body and not title and title_key not in self.errors:
                self.add_error(title_key, "본문에 어울리는 제목을 입력해 주세요.")
            if title:
                sections.append({"title": title, "body": body})
        self.instance.content = {
            "headline": data.get("headline", ""),
            "description": data.get("description", ""),
            "phone": data.get("phone", ""),
            "sections": sections,
        }
        return data

    class Meta:
        model = HostingRequest
        fields = [
            "site_type", "service_name", "subdomain", "web_server",
            "template_id", "primary_color", "secondary_color", "background_color",
        ]
        widgets = {
            "site_type": forms.RadioSelect(),
            "service_name": forms.TextInput(attrs={"placeholder": "예: 나의 포트폴리오"}),
            "subdomain": forms.TextInput(attrs={
                "placeholder": "myportfolio", "autocomplete": "off",
                "autocapitalize": "none", "spellcheck": "false",
            }),
            "template_id": forms.RadioSelect(),
            "primary_color": forms.TextInput(attrs={
                "placeholder": "#2563EB", "pattern": "#[0-9A-Fa-f]{6}", "spellcheck": "false",
            }),
            "secondary_color": forms.TextInput(attrs={
                "placeholder": "#F1F5F9", "pattern": "#[0-9A-Fa-f]{6}", "spellcheck": "false",
            }),
            "background_color": forms.TextInput(attrs={
                "placeholder": "#FFFFFF", "pattern": "#[0-9A-Fa-f]{6}", "spellcheck": "false",
            }),
        }
        labels = {
            "site_type": "사이트 유형", "service_name": "프로젝트 이름",
            "subdomain": "희망 서브도메인", "web_server": "웹 서버",
            "template_id": "디자인 종류", "primary_color": "메인 색상",
            "secondary_color": "보조 색상", "background_color": "배경 색상",
        }
