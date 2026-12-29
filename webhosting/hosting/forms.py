import os

from django import forms

from .images import validate_image
from .models import HostingRequest


class HostingRequestForm(forms.ModelForm):
    purpose = forms.CharField(
        label="사이트 목적", max_length=200, required=False,
        widget=forms.TextInput(attrs={"placeholder": "예: 작품 소개 및 제작 문의"}),
    )
    headline = forms.CharField(
        label="메인 제목", max_length=100, required=False,
        widget=forms.TextInput(attrs={"placeholder": "예: 색과 형태로 만드는 이야기"}),
    )
    description = forms.CharField(
        label="소개글", max_length=600, required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "방문자에게 보여줄 소개글을 작성하세요."}),
    )
    body = forms.CharField(
        label="내용", max_length=5000, required=False,
        widget=forms.Textarea(attrs={"rows": 7, "placeholder": "주요 작품, 작업 과정, 의뢰 방법 등을 자유롭게 작성하세요."}),
    )
    phone = forms.RegexField(
        label="연락처", required=False, max_length=30,
        regex=r"\A\+?[0-9() .-]*[0-9][0-9() .-]*\Z",
        error_messages={"invalid": "숫자와 전화번호 구분 기호를 사용해 주세요."},
        widget=forms.TextInput(attrs={"type": "tel", "placeholder": "예: 02-123-4567"}),
    )
    style = forms.CharField(
        label="디자인 스타일", required=False, max_length=100,
        widget=forms.TextInput(attrs={"list": "style-presets", "placeholder": "스타일을 선택하거나 직접 입력하세요."}),
    )
    instructions = forms.CharField(
        label="추가 요청", required=False, max_length=1000,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "예: 첫 화면 오른쪽에 대표 이미지를 크게 배치해 주세요."}),
    )
    image_file = forms.FileField(
        label="이미지 파일", required=False,
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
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

        if self.is_bound and self.data.get("site_type") == "grav":
            for key in self.fields.keys() - {"site_type", "service_name", "subdomain"}:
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
        fields = [
            "site_type", "service_name", "subdomain",
            "primary_color", "secondary_color", "background_color",
        ]
        widgets = {
            "site_type": forms.RadioSelect(),
            "service_name": forms.TextInput(attrs={"placeholder": "예: 모루 스튜디오"}),
            "subdomain": forms.TextInput(attrs={
                "placeholder": "moru", "autocomplete": "off",
                "autocapitalize": "none", "spellcheck": "false",
            }),
            "primary_color": forms.TextInput(attrs={"pattern": "#[0-9A-Fa-f]{6}", "spellcheck": "false"}),
            "secondary_color": forms.TextInput(attrs={"pattern": "#[0-9A-Fa-f]{6}", "spellcheck": "false"}),
            "background_color": forms.TextInput(attrs={"pattern": "#[0-9A-Fa-f]{6}", "spellcheck": "false"}),
        }
        labels = {
            "site_type": "사이트 유형", "service_name": "프로젝트 이름",
            "subdomain": "희망 서브도메인", "primary_color": "메인 색상",
            "secondary_color": "보조 색상", "background_color": "배경 색상",
        }
