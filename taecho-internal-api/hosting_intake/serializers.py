from django.core.validators import RegexValidator
from rest_framework import serializers

from .models import HostingRequest


class PlainText(serializers.CharField):
    def to_internal_value(self, data):
        if not isinstance(data, str) or "\x00" in data:
            self.fail("invalid")
        return super().to_internal_value(data)


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, dict) and set(data) - self.fields.keys():
            raise serializers.ValidationError({"non_field_errors": ["지원하지 않는 항목이 있습니다."]})
        return super().to_internal_value(data)


class ContentSerializer(StrictSerializer):
    headline = PlainText(max_length=100)
    description = PlainText(max_length=600)
    body = PlainText(max_length=5000)
    phone = PlainText(
        validators=[RegexValidator(r"\A\+?[0-9() .-]*[0-9][0-9() .-]*\Z")],
        max_length=30, required=False, allow_blank=True, default="",
    )


class AIOptionsSerializer(StrictSerializer):
    purpose = PlainText(max_length=200)
    style = PlainText(max_length=100, required=False, allow_blank=True, default="")
    instructions = PlainText(max_length=1000, required=False, allow_blank=True, default="")


class HostingRequestSerializer(StrictSerializer):
    request_id = serializers.UUIDField()
    service_name = PlainText(max_length=100)
    subdomain = serializers.RegexField(
        regex=r"\A[a-z0-9][a-z0-9-]{1,30}[a-z0-9]\Z",
        min_length=3, max_length=32, trim_whitespace=False,
    )
    grav_admin_id = serializers.RegexField(
        regex=r"\A[a-z0-9][a-z0-9_-]{2,15}\Z",
        min_length=3, max_length=16, trim_whitespace=False, required=False,
    )
    site_type = serializers.ChoiceField(
        choices=[choice for choice in HostingRequest.SITE_TYPES if choice[0] != "template"]
    )
    web_server = serializers.ChoiceField(choices=["nginx"])
    template_id = PlainText(allow_blank=True, default="", max_length=20)
    primary_color = serializers.RegexField(
        regex=r"\A#[0-9a-fA-F]{6}\Z", trim_whitespace=False, allow_blank=True, default=""
    )
    secondary_color = serializers.RegexField(
        regex=r"\A#[0-9a-fA-F]{6}\Z", trim_whitespace=False, allow_blank=True, default=""
    )
    background_color = serializers.RegexField(
        regex=r"\A#[0-9a-fA-F]{6}\Z", trim_whitespace=False, allow_blank=True, default=""
    )
    content = serializers.DictField()
    ai_options = serializers.DictField(default=dict)
    image_id = serializers.UUIDField(allow_null=True, default=None)

    def validate(self, data):
        colors = ("primary_color", "secondary_color", "background_color")
        if data["site_type"] == "grav":
            data.setdefault("grav_admin_id", "admin")
            if (
                data["template_id"] or data["content"] or data["ai_options"]
                or data["image_id"] or any(data[key] for key in colors)
            ):
                raise serializers.ValidationError("Grav에는 AI 제작 설정을 사용할 수 없습니다.")
            return data

        if "grav_admin_id" in self.initial_data:
            raise serializers.ValidationError({"grav_admin_id": "Grav 신청에만 사용할 수 있습니다."})
        if "template_id" in self.initial_data:
            raise serializers.ValidationError("AI 제작에는 지정 템플릿을 사용할 수 없습니다.")
        if not all(data[key] for key in colors):
            raise serializers.ValidationError("메인, 보조, 배경 색상을 모두 입력해 주세요.")
        content = ContentSerializer(data=data["content"])
        content.is_valid(raise_exception=True)
        data["content"] = content.validated_data
        options = AIOptionsSerializer(data=data["ai_options"])
        options.is_valid(raise_exception=True)
        data["ai_options"] = options.validated_data
        return data
