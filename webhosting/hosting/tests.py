from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from PIL import Image

from .images import validate_image


class ImageUploadTests(SimpleTestCase):
    def upload(self, name, image_format, content_type):
        buffer = BytesIO()
        Image.new("RGB", (8, 8)).save(buffer, format=image_format)
        return SimpleUploadedFile(name, buffer.getvalue(), content_type)

    def test_matching_extensions(self):
        for name, image_format, content_type in (
            ("photo.jpg", "JPEG", "image/jpeg"),
            ("photo.JPEG", "JPEG", "image/jpeg"),
            ("photo.png", "PNG", "image/png"),
            ("photo.webp", "WEBP", "image/webp"),
        ):
            with self.subTest(name=name):
                upload = self.upload(name, image_format, content_type)
                self.assertEqual(validate_image(upload)["media_type"], content_type)

    def test_missing_disallowed_or_mismatched_extension(self):
        for name in ("photo", "photo.png.txt", "photo.jpg", "photo.webp"):
            with self.subTest(name=name):
                upload = self.upload(name, "PNG", "image/png")
                with self.assertRaises(ValidationError):
                    validate_image(upload)

    def test_mismatched_mime_type(self):
        upload = self.upload("photo.png", "PNG", "image/jpeg")
        with self.assertRaises(ValidationError):
            validate_image(upload)
