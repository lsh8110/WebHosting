from django.core.validators import RegexValidator
from rest_framework import serializers

from .models import HostingRequest


class PlainText(serializers.CharField):
    def to_internal_value(self, data):
        if not isinstance(data, str) or "\x00" in data:
            self.fail("invalid")
        return super().to_internal_value(data)


class SectionSerializer(serializers.Serializer):
    title = PlainText(max_length=80)
    body = PlainText(max_length=1000, allow_blank=True)


class ContentSerializer(serializers.Serializer):
    headline = PlainText(max_length=100)
    description = PlainText(max_length=600)
    phone = PlainText(
        validators=[RegexValidator(r"\A\+?[0-9() .-]*[0-9][0-9() .-]*\Z")],
        max_length=30, required=False, allow_blank=True,
    )
    sections = SectionSerializer(many=True, max_length=3)


class HostingRequestSerializer(serializers.Serializer):
    request_id = serializers.UUIDField()
    service_name = serializers.CharField(max_length=100)
    subdomain = serializers.RegexField(
        regex=r"\A[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z",
        max_length=63,
        trim_whitespace=False,
    )
    site_type = serializers.ChoiceField(choices=HostingRequest.SITE_TYPES, default="template")
    web_server = serializers.ChoiceField(choices=HostingRequest._meta.get_field("web_server").choices)
    template_id = serializers.ChoiceField(
        choices=HostingRequest._meta.get_field("template_id").choices, allow_blank=True, default=""
    )
    primary_color = serializers.RegexField(
        regex=r"\A#[0-9a-fA-F]{6}\Z", trim_whitespace=False, allow_blank=True, default=""
    )
    secondary_color = serializers.RegexField(
        regex=r"\A#[0-9a-fA-F]{6}\Z", trim_whitespace=False, allow_blank=True, default=""
    )
    background_color = serializers.RegexField(
        regex=r"\A#[0-9a-fA-F]{6}\Z", trim_whitespace=False, allow_blank=True, default=""
    )
    content = serializers.DictField(default=dict)

    def validate(self, data):
        options = ("template_id", "primary_color", "secondary_color")
        if data["site_type"] == "grav":
            if (
                data["web_server"] != "nginx"
                or any(data[key] for key in options)
                or data["background_color"]
                or data["content"]
            ):
                raise serializers.ValidationError("Grav에는 Nginx만 사용하며 템플릿 입력값은 받지 않습니다.")
            return data

        # 이전 포털은 배경 색상을 보내지 않는다. 새 요청의 빈 값은 거부한다.
        if "background_color" in self.initial_data:
            options += ("background_color",)
        if not all(data[key] for key in options):
            raise serializers.ValidationError("지정 템플릿과 색상을 확인해 주세요.")
        # 이전 포털에서 보내는 7개 필드 요청은 그대로 수용한다.
        if "site_type" not in self.initial_data and "content" not in self.initial_data:
            return data
        content = ContentSerializer(data=data["content"])
        content.is_valid(raise_exception=True)
        data["content"] = content.validated_data
        return data
