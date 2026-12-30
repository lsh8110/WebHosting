from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .images import validate_image
from .models import HostingRequest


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


class DeletionRequestTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="owner")
        self.hosting = HostingRequest.objects.create(
            user=self.owner, service_name="테스트", subdomain="example", status="completed",
            domain="example.taecho.kro.kr",
        )
        self.url = reverse("hosting:deletion_request", args=[self.hosting.id])
        self.status_url = reverse("hosting:status", args=[self.hosting.id])
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.owner)
        self.csrf = self.client.get(self.status_url).cookies["csrftoken"].value

    @patch("hosting.views.request_deletion")
    def test_only_owner_with_csrf_can_submit(self, send):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.client.force_login(get_user_model().objects.create_user(username="other"))
        self.assertEqual(self.client.post(self.url, HTTP_X_CSRFTOKEN=self.csrf).status_code, 404)
        send.assert_not_called()

    @patch("hosting.services.requests.post")
    def test_receipt_and_retry(self, post):
        with patch.dict("os.environ", INTERNAL_API_URL="https://internal/api/hosting/requests/",
                        INTERNAL_API_TOKEN="test-only"):
            post.return_value.status_code = 503
            response = self.client.post(self.url, HTTP_X_CSRFTOKEN=self.csrf, follow=True)
            self.assertContains(response, "삭제 요청 접수를 확인하지 못했습니다.")
            self.hosting.refresh_from_db()
            self.assertIsNone(self.hosting.deletion_requested_at)

            received = timezone.now()
            post.return_value.status_code = 201
            post.return_value.json.return_value = {
                "request_id": str(self.hosting.id), "deletion_requested_at": received.isoformat(),
            }
            for _ in range(2):
                response = self.client.post(self.url, HTTP_X_CSRFTOKEN=self.csrf, follow=True)
                self.assertContains(response, "관리자가 삭제 요청을 접수했습니다.")
            self.assertEqual(post.call_count, 2)
            self.hosting.refresh_from_db()
            self.assertEqual(self.hosting.deletion_requested_at, received)
            self.assertEqual(self.hosting.status, "completed")
            self.assertEqual(self.hosting.domain, "example.taecho.kro.kr")
