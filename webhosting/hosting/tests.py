from datetime import datetime, timezone as datetime_timezone
from io import BytesIO
from unittest.mock import Mock, patch

import requests
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .images import validate_image
from .models import HostingRequest
from .progress import format_time


class HostingRequestValidationTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user(username="applicant"))
        self.url = reverse("hosting:request")
        self.data = {"site_type": "grav", "service_name": "테스트", "subdomain": "abc", "grav_admin_id": "abc-admin"}

    @patch("hosting.views.send_hosting_request")
    def test_invalid_subdomains_are_neither_saved_nor_sent(self, send):
        for name in ("a", "ab", "-ab", "ab-", "ABC", "a.b", "a" * 33):
            with self.subTest(name=name):
                response = self.client.post(self.url, {**self.data, "subdomain": name})
                self.assertIn("subdomain", response.context["form"].errors)
        self.assertFalse(HostingRequest.objects.exists())
        send.assert_not_called()

    @patch("hosting.views.send_hosting_request")
    def test_valid_subdomain_boundaries(self, send):
        for name in ("a-b", "a" * 32):
            response = self.client.post(self.url, {**self.data, "subdomain": name})
            self.assertEqual(response.status_code, 302)
        self.assertEqual(send.call_count, 2)

    @patch("hosting.views.send_hosting_request")
    def test_legacy_grav_submission_uses_admin(self, send):
        self.data.pop("grav_admin_id")
        self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        self.assertEqual(HostingRequest.objects.get().grav_admin_id, "admin")

    @patch("hosting.views.send_hosting_request")
    def test_invalid_ai_fields_block_submission(self, send):
        data = {
            **self.data, "site_type": "ai", "purpose": "소개", "headline": "제목",
            "description": "소개글", "body": "본문", "primary_color": "#00580A",
            "secondary_color": "#F1F5F9", "background_color": "#FFFFFF",
        }
        for name, value in (
            ("body", "가" * 5001), ("purpose", "   "), ("phone", "abc"),
            ("primary_color", "#fff"), ("image_file", SimpleUploadedFile("bad.jpg", b"bad", "image/jpeg")),
        ):
            with self.subTest(field=name):
                response = self.client.post(self.url, {**data, name: value})
                self.assertIn(name, response.context["form"].errors)
        self.assertFalse(HostingRequest.objects.exists())
        send.assert_not_called()

    def test_form_shows_limits(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'minlength="3"')
        self.assertContains(response, "3~32자")
        self.assertContains(response, "3~16자")
        self.assertContains(response, "최대 5000자")
        self.assertContains(response, "#과 16진수 6자리", count=3)


    @patch("hosting.views.send_hosting_request")
    def test_invalid_grav_admin_ids_are_rejected(self, send):
        for name in ("", "ab", "-admin", "_admin", "Admin", "abc.def", "a" * 17, " abc"):
            with self.subTest(name=name):
                response = self.client.post(self.url, {**self.data, "grav_admin_id": name})
                self.assertIn("grav_admin_id", response.context["form"].errors)
        self.assertFalse(HostingRequest.objects.exists())
        send.assert_not_called()

    @patch.dict("os.environ", INTERNAL_API_URL="https://internal/api/hosting/requests/", INTERNAL_API_TOKEN="test-only")
    @patch("hosting.services.requests.post")
    def test_only_grav_sends_and_saves_admin_id(self, post):
        post.return_value.status_code = 201
        self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        self.assertEqual(post.call_args.kwargs["json"]["grav_admin_id"], "abc-admin")
        self.assertEqual(HostingRequest.objects.get(subdomain="abc").grav_admin_id, "abc-admin")
        ai = {
            **self.data, "site_type": "ai", "subdomain": "ai-test", "purpose": "소개", "headline": "제목",
            "description": "소개글", "body": "본문", "primary_color": "#00580A",
            "secondary_color": "#F1F5F9", "background_color": "#FFFFFF",
        }
        self.assertEqual(self.client.post(self.url, ai).status_code, 302)
        self.assertNotIn("grav_admin_id", post.call_args.kwargs["json"])
        self.assertEqual(HostingRequest.objects.get(subdomain="ai-test").grav_admin_id, "")


@patch.dict("os.environ", INTERNAL_API_URL="https://internal/api/hosting/requests/", INTERNAL_API_TOKEN="test-only")
class GravLoginTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="owner")
        self.hosting = HostingRequest.objects.create(
            user=user, site_type="grav", service_name="테스트", subdomain="myblog", grav_admin_id="myblog-admin",
            domain="myblog.taecho.kro.kr", status="completed",
        )
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(user)
        self.status_url = reverse("hosting:status", args=[self.hosting.id])
        self.reveal = reverse("hosting:grav_login", args=[self.hosting.id])
        self.confirm = reverse("hosting:grav_login_confirm", args=[self.hosting.id])
        self.csrf = self.client.get(self.status_url).cookies["csrftoken"].value
        self.api_url = f"https://internal/api/hosting/requests/{self.hosting.id}/grav-login/"
        self.credentials = {
            "request_id": str(self.hosting.id), "login_url": "https://myblog.taecho.kro.kr/admin",
            "username": "myblog-admin", "password": "test-only-password",
        }

    def submit(self, url):
        return self.client.post(url, HTTP_X_CSRFTOKEN=self.csrf)

    @patch("hosting.services.requests.request")
    def test_credential_actions_require_owner_csrf_and_completed_grav(self, api):
        for url in (self.reveal, self.confirm):
            self.assertEqual(self.client.get(url).status_code, 405)
            self.assertEqual(self.client.post(url).status_code, 403)
            self.assertEqual(Client().post(url).status_code, 302)
        self.hosting.status = "creating"
        self.hosting.save()
        self.assertEqual(self.submit(self.reveal).status_code, 409)
        self.assertEqual(self.submit(self.confirm).status_code, 409)
        self.hosting.status = "completed"
        self.hosting.site_type = "ai"
        self.hosting.save()
        self.assertEqual(self.submit(self.reveal).status_code, 404)
        self.hosting.site_type = "grav"
        self.hosting.save()
        self.client.force_login(get_user_model().objects.create_user(username="other"))
        for url in (self.reveal, self.confirm):
            self.assertEqual(self.submit(url).status_code, 404)
        api.assert_not_called()

    @patch("hosting.services.requests.request")
    def test_one_time_credentials_are_only_fetched_on_explicit_post(self, api):
        api.return_value = Mock(status_code=200)
        api.return_value.json.return_value = self.credentials
        for url in (self.status_url, reverse("hosting:history"), reverse("hosting:history_data")):
            response = self.client.get(url)
            self.assertContains(response, "myblog-admin")
            self.assertNotContains(response, self.credentials["password"])
        snapshot = self.client.get(reverse("hosting:status_data", args=[self.hosting.id]))
        self.assertNotContains(snapshot, self.credentials["password"])
        self.assertNotIn("password", snapshot.json())
        api.assert_not_called()

        response = self.submit(self.reveal)
        self.assertEqual(response.json()["password"], self.credentials["password"])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(set(response.json()), {"username", "login_url", "password"})
        options = {"headers": {"Authorization": "Bearer test-only"}, "timeout": 5, "allow_redirects": False}
        api.assert_called_once_with("GET", self.api_url, **options)
        self.assertNotIn(self.credentials["password"], str(dict(self.client.session)))
        self.assertNotIn(self.credentials["password"], str(HostingRequest.objects.values().get()))

        api.return_value.json.return_value = {"request_id": str(self.hosting.id), "confirmed": True}
        for _ in range(2):
            result = self.submit(self.confirm)
            self.assertEqual(result.json(), {"confirmed": True})
            self.assertIn("no-store", result["Cache-Control"])
            api.assert_called_with("DELETE", self.api_url, **options)
        api.return_value.status_code = 410
        self.assertEqual(self.submit(self.reveal).status_code, 410)

    @patch("hosting.services.requests.request")
    def test_errors_and_wrong_credentials_do_not_leak_passwords(self, api):
        api.return_value.json.return_value = self.credentials
        for status, expected in ((403, 503), (404, 503), (409, 409), (410, 410)):
            api.return_value.status_code = status
            response = self.submit(self.reveal)
            self.assertEqual(response.status_code, expected)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertNotIn("password", response.json())
        api.return_value.status_code = 200
        for field, value in (("login_url", "https://other.example/admin"), ("username", "other"), ("request_id", "bad")):
            api.return_value.json.return_value = {**self.credentials, field: value}
            response = self.submit(self.reveal)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("password", response.json())
        api.side_effect = requests.Timeout()
        self.assertEqual(self.submit(self.confirm).status_code, 503)


class HostingProgressTests(TestCase):
    def test_rejection_reason_and_seoul_time(self):
        user = get_user_model().objects.create_user(username="applicant")
        self.client.force_login(user)
        hosting = HostingRequest.objects.create(
            user=user, service_name="테스트", subdomain="example", status="failed",
            submitted_at=datetime(2026, 1, 1, 16, 30, tzinfo=datetime_timezone.utc),
            failure_message="서브도메인 사용 불가",
        )
        detail = self.client.get(reverse("hosting:status_data", args=[hosting.pk])).json()
        self.assertEqual(detail["progress"], 25)
        self.assertEqual(detail["steps"][0]["time"], "2026.01.02 01:30")
        self.assertEqual(detail["failure_message"], "서브도메인 사용 불가")
        self.assertContains(self.client.get(reverse("hosting:status", args=[hosting.pk])), "서브도메인 사용 불가")

    def test_deletion_states_take_priority_over_receipt(self):
        user = get_user_model().objects.create_user(username="applicant")
        self.client.force_login(user)
        hosting = HostingRequest.objects.create(
            user=user, service_name="테스트", subdomain="example", completed_at=timezone.now(),
            deletion_requested_at=timezone.now(), domain="example.taecho.kro.kr",
        )
        for status, label, selected in (("deleting", "삭제 중", "active"), ("delete_failed", "삭제 실패", "failed")):
            with self.subTest(status=status):
                hosting.status = status
                hosting.failure_message = "삭제 처리 실패" if status == "delete_failed" else ""
                hosting.save()
                detail = self.client.get(reverse("hosting:status_data", args=[hosting.pk])).json()
                self.assertEqual(detail["status_label"], label)
                self.assertEqual(detail["failure_message"], hosting.failure_message)
                self.assertEqual(detail["domain_url"], "")
                self.assertTrue(detail["deletion_active"])
                history = self.client.get(reverse("hosting:history_data"), {"status": selected}).json()["requests"][0]
                self.assertEqual(history["status_label"], label)
                self.assertTrue(history["deletion_active"])

    def test_progress_matches_in_detail_and_history(self):
        user = get_user_model().objects.create_user(username="applicant")
        self.client.force_login(user)
        hosting = HostingRequest.objects.create(user=user, service_name="테스트", subdomain="example")
        detail_url = reverse("hosting:status_data", args=[hosting.pk])
        history_url = reverse("hosting:history_data")
        for status, expected in (
            ("pending", 0), ("submitted", 25), ("approved", 50), ("creating", 50),
            ("deployed", 75), ("completed", 100),
        ):
            with self.subTest(status=status):
                hosting.status = status
                hosting.save(update_fields=["status"])
                detail = self.client.get(detail_url).json()
                history = self.client.get(history_url).json()["requests"][0]
                self.assertEqual(detail["progress"], expected)
                self.assertEqual(history["progress"], expected)
                self.assertEqual(detail["completed_steps"], expected // 25)
                if status == "approved":
                    self.assertEqual(detail["steps"][1]["state"], "done")
                    self.assertEqual(detail["status_label"], "승인 완료")
                    self.assertEqual(self.client.get(history_url, {"status": "active"}).json()["requests"], [history])

    def test_failed_request_retains_last_confirmed_step(self):
        user = get_user_model().objects.create_user(username="applicant")
        self.client.force_login(user)
        hosting = HostingRequest.objects.create(
            user=user, service_name="테스트", subdomain="example", status="failed",
            submitted_at=timezone.now(), approved_at=timezone.now(),
        )
        detail = self.client.get(reverse("hosting:status_data", args=[hosting.pk])).json()
        self.assertEqual(detail["progress"], 50)
        self.assertEqual(detail["steps"][2]["state"], "failed")


class MissingPageTests(SimpleTestCase):
    def test_missing_page_has_no_default_page_or_redirect(self):
        response = self.client.get("/missing-page/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.content, b"")
        self.assertEqual(self.client.get("/").status_code, 200)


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

    def test_deleted_status_replaces_receipt_in_detail_and_history(self):
        self.hosting.site_type = "grav"
        self.hosting.completed_at = timezone.now()
        self.hosting.deletion_requested_at = timezone.now()
        self.hosting.save()
        history_url = reverse("hosting:history_data")
        self.assertEqual(self.client.get(history_url).json()["requests"][0]["status_label"], "삭제 요청 접수")

        self.hosting.status = "deleted"
        self.hosting.deleted_at = timezone.now()
        self.hosting.save()
        deleted_at = format_time(self.hosting.deleted_at)
        detail = self.client.get(self.status_url)
        self.assertContains(detail, "삭제 완료")
        self.assertContains(detail, deleted_at)
        self.assertNotContains(detail, "https://example.taecho.kro.kr")
        snapshot = self.client.get(reverse("hosting:status_data", args=[self.hosting.id])).json()
        self.assertEqual(snapshot["status_label"], "삭제 완료")
        self.assertEqual(snapshot["deleted_at"], deleted_at)
        self.assertTrue(snapshot["terminal"])
        self.assertEqual(snapshot["domain_url"], "")
        self.assertEqual(snapshot["completed_steps"], 4)

        history = self.client.get(reverse("hosting:history"), {"status": "deleted"})
        self.assertContains(history, "삭제 완료")
        self.assertContains(history, deleted_at)
        item = self.client.get(history_url, {"status": "deleted"}).json()["requests"][0]
        self.assertEqual(item["status_label"], "삭제 완료")
        self.assertEqual(item["deleted_at"], deleted_at)
        self.assertEqual(self.client.get(history_url, {"status": "completed"}).json()["requests"], [])

    @patch("hosting.views.request_deletion")
    def test_deleted_site_cannot_be_requested_again_without_receipt(self, send):
        self.hosting.status = "deleted"
        self.hosting.deleted_at = timezone.now()
        self.hosting.save()
        response = self.client.post(self.url, HTTP_X_CSRFTOKEN=self.csrf)
        self.assertRedirects(response, self.status_url)
        send.assert_not_called()
