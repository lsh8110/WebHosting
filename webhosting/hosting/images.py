from io import BytesIO
from pathlib import Path

from django.core.exceptions import ValidationError
from PIL import Image

MAX_BYTES = 4 * 1024 * 1024
FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
IMAGE_EXTENSIONS = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def validate_image(upload):
    """파일명 확장자, MIME 유형, 실제 이미지 형식이 일치하는지 확인한다."""
    extension = Path(upload.name).suffix.lower()
    if extension not in IMAGE_EXTENSIONS:
        raise ValidationError("확장자가 .jpg, .jpeg, .png, .webp인 파일만 첨부할 수 있습니다.")
    if not 0 < upload.size <= MAX_BYTES:
        raise ValidationError("이미지는 4MB 이하로 첨부해 주세요.")
    raw = upload.read(MAX_BYTES + 1)
    if len(raw) != upload.size:
        raise ValidationError("이미지 파일 크기가 올바르지 않습니다.")
    try:
        with Image.open(BytesIO(raw), formats=list(FORMATS)) as image:
            media_type = FORMATS[image.format]
            if IMAGE_EXTENSIONS[extension] != media_type:
                raise ValidationError("파일 확장자와 실제 이미지 형식이 일치하지 않습니다.")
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
