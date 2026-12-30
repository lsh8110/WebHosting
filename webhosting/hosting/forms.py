import os

from django import forms

from .images import IMAGE_EXTENSIONS, MAX_BYTES, validate_image
from .models import HostingRequest


class HostingRequestForm(forms.ModelForm):
    subdomain = forms.CharField(
        label="희망 서브도메인", min_length=3, max_length=32, strip=False,
        error_messages={"min_length": "서브도메인은 3자 이상 입력해 주세요."},
        widget=forms.TextInput(attrs={
            "placeholder": "예: my-site", "autocomplete": "off",
            "autocapitalize": "none", "spellcheck": "false",
            "pattern": r"[a-z0-9][a-z0-9\-]{1,30}[a-z0-9]",
            "title": "3~32자로 입력해 주세요. 처음과 끝은 영문 소문자 또는 숫자여야 하고 중간에는 하이픈을 쓸 수 있습니다.",
        }),
    )
    grav_admin_id = forms.RegexField(
        label="관리자 아이디", min_length=3, max_length=16, strip=False,
        regex=r"\A[a-z0-9][a-z0-9_-]{2,15}\Z",
        error_messages={"invalid": "영문 소문자 또는 숫자로 시작하고 소문자, 숫자, 하이픈, 밑줄만 사용해 주세요."},
        widget=forms.TextInput(attrs={
            "placeholder": "예: myblog-admin", "autocomplete": "off",
            "autocapitalize": "none", "spellcheck": "false",
            "pattern": r"[a-z0-9][a-z0-9_\-]{2,15}",
            "title": "3~16자로 입력해 주세요. 영문 소문자 또는 숫자로 시작하고 하이픈, 밑줄도 사용할 수 있습니다.",
        }),
    )
    purpose = forms.CharField(
        label="사이트 목적", max_length=200, required=False,
        widget=forms.TextInput(attrs={"placeholder": "예: 서비스 소개 및 상담 문의"}),
    )
    headline = forms.CharField(
        label="메인 제목", max_length=100, required=False,
        widget=forms.TextInput(attrs={"placeholder": "첫 화면에 표시할 제목"}),
    )
    description = forms.CharField(
        label="소개글", max_length=600, required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "방문자에게 보여줄 소개글을 작성하세요."}),
    )
    body = forms.CharField(
        label="내용", max_length=5000, required=False,
        widget=forms.Textarea(attrs={"rows": 7, "placeholder": "서비스, 이용 방법, 운영 시간 등 페이지에 담을 내용을 작성하세요."}),
    )
    phone = forms.RegexField(
        label="연락처", required=False, max_length=30,
        regex=r"\A\+?[0-9() .-]*[0-9][0-9() .-]*\Z",
        error_messages={"invalid": "숫자와 전화번호 구분 기호를 사용해 주세요."},
        widget=forms.TextInput(attrs={
            "type": "tel", "placeholder": "예: 02-123-4567",
            "pattern": r"\+?[0-9\(\) .\-]*[0-9][0-9\(\) .\-]*",
            "title": "숫자와 전화번호 구분 기호를 사용해 주세요. +는 맨 앞에만 쓸 수 있습니다.",
        }),
    )
    style = forms.CharField(
        label="디자인 스타일", required=False, max_length=100,
        widget=forms.TextInput(attrs={"list": "style-presets", "placeholder": "선택 또는 직접 입력"}),
    )
    instructions = forms.CharField(
        label="추가 요청", required=False, max_length=1000,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "예: 연락처를 페이지 하단에 표시해 주세요."}),
    )
    image_file = forms.FileField(
        label="이미지 파일", required=False,
        widget=forms.FileInput(attrs={
            "accept": ",".join(IMAGE_EXTENSIONS), "data-max-bytes": MAX_BYTES,
        }),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial.setdefault("primary_color", "#2563EB")
        self.initial.setdefault("secondary_color", "#F1F5F9")
        self.initial.setdefault("background_color", "#FFFFFF")
        self.fields["site_type"].choices = [
            choice for choice in HostingRequest.SITE_TYPES if choice[0] != "template"
        ]
        self.domain_suffix = os.environ.get("HOSTING_BASE_DOMAIN", "").strip().strip(".")
        self.domain_is_example = not self.domain_suffix
        if self.domain_is_example:
            self.domain_suffix = "example.com"

        site_type = self.data.get("site_type") if self.is_bound else self.initial.get("site_type")
        grav = site_type == "grav"
        self.fields["grav_admin_id"].disabled = not grav
        self.fields["grav_admin_id"].required = grav
        if self.is_bound and grav:
            if "grav_admin_id" not in self.data:
                # 구형 신청서에는 관리자 아이디 입력란이 없었다.
                self.data = self.data.copy()
                self.data["grav_admin_id"] = "admin"
            for key in self.fields.keys() - {"site_type", "service_name", "subdomain", "grav_admin_id"}:
                self.fields[key].disabled = True
                self.initial[key] = None if key == "image_file" else ""

        for field in self.fields.values():
            if not isinstance(field.widget, forms.RadioSelect):
                field.widget.attrs["class"] = "form-control"

    def clean_image_file(self):
        upload = self.cleaned_data.get("image_file")
        if upload:
            return validate_image(upload)
        return None

    def clean(self):
        data = super().clean()
        self.instance.web_server = "nginx"
        self.instance.template_id = ""
        if data.get("site_type") == "grav":
            self.instance.content = {}
            self.instance.ai_options = {}
            return data

        for field in ("purpose", "headline", "description", "body", "primary_color", "secondary_color", "background_color"):
            if not data.get(field) and field not in self.errors:
                self.add_error(field, "필수 입력 항목입니다.")

        self.instance.content = {
            key: data.get(key, "") for key in ("headline", "description", "body", "phone")
        }
        self.instance.ai_options = {
            key: data.get(key, "") for key in ("purpose", "style", "instructions")
        }
        return data

    class Meta:
        model = HostingRequest
        color_attrs = {
            "pattern": "#[0-9A-Fa-f]{6}", "spellcheck": "false",
            "title": "#으로 시작하는 16진수 6자리를 입력해 주세요. 예시 #00580A",
        }
        fields = [
            "site_type", "service_name", "subdomain", "grav_admin_id",
            "primary_color", "secondary_color", "background_color",
        ]
        widgets = {
            "site_type": forms.RadioSelect(),
            "service_name": forms.TextInput(attrs={"placeholder": "예: 회사 소개 사이트"}),
            "primary_color": forms.TextInput(attrs=color_attrs),
            "secondary_color": forms.TextInput(attrs=color_attrs),
            "background_color": forms.TextInput(attrs=color_attrs),
        }
        labels = {
            "site_type": "사이트 유형", "service_name": "프로젝트 이름",
            "primary_color": "메인 색상",
            "secondary_color": "보조 색상", "background_color": "배경 색상",
        }
