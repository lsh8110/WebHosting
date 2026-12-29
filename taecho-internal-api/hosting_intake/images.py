from io import BytesIO

from django.core.exceptions import ValidationError
from PIL import Image

MAX_BYTES = 4 * 1024 * 1024
FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


def validate_image(upload):
    """브라우저가 보낸 MIME 형식과 실제 파일을 함께 확인한다."""
    if not 0 < upload.size <= MAX_BYTES:
        raise ValidationError("이미지는 4MB 이하로 첨부해 주세요.")
    raw = upload.read(MAX_BYTES + 1)
    if len(raw) != upload.size:
        raise ValidationError("이미지 파일 크기가 올바르지 않습니다.")
    try:
        with Image.open(BytesIO(raw), formats=list(FORMATS)) as image:
            media_type = FORMATS[image.format]
            if media_type != upload.content_type or getattr(image, "is_animated", False):
                raise ValidationError("JPG, PNG, WebP 정지 이미지 한 장을 첨부해 주세요.")
            if image.width * image.height > 12_000_000:
                raise ValidationError("이미지는 1,200만 픽셀 이하여야 합니다.")
            image.verify()
        with Image.open(BytesIO(raw), formats=list(FORMATS)) as image:
            image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValidationError("이미지를 읽을 수 없습니다. 다른 파일을 선택해 주세요.") from exc
    return {"media_type": media_type, "data": raw}
