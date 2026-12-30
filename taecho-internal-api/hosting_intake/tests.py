import json
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase
from django.urls import reverse

from .models import HostingRequest


@patch.dict("os.environ", INTERNAL_API_TOKEN="test-only")
class CreationRequestTests(TestCase):
    def test_grav_admin_id_and_legacy_default(self):
        for name, expected in (("myblog-admin", "myblog-admin"), (None, "admin")):
            identifier = str(uuid4())
            payload = {
                "request_id": identifier, "service_name": "테스트", "subdomain": "myblog",
                "web_server": "nginx", "site_type": "grav", "content": {},
            }
            if name:
                payload["grav_admin_id"] = name
            response = self.client.post(
                reverse("hosting-request-create"), json.dumps(payload), content_type="application/json",
                HTTP_AUTHORIZATION="Bearer test-only", HTTP_IDEMPOTENCY_KEY=identifier,
            )
            self.assertEqual(response.status_code, 201)
            self.assertEqual(HostingRequest.objects.get(pk=identifier).grav_admin_id, expected)

    def test_invalid_admin_id_and_ai_admin_id_are_rejected(self):
        for site_type, name in (("grav", "_admin"), ("grav", "a" * 17), ("ai", "myblog-admin")):
            identifier = str(uuid4())
            payload = {
                "request_id": identifier, "service_name": "테스트", "subdomain": "myblog",
                "web_server": "nginx", "site_type": site_type, "content": {}, "grav_admin_id": name,
            }
            response = self.client.post(
                reverse("hosting-request-create"), json.dumps(payload), content_type="application/json",
                HTTP_AUTHORIZATION="Bearer test-only", HTTP_IDEMPOTENCY_KEY=identifier,
            )
            self.assertEqual(response.status_code, 400)
            self.assertIn("grav_admin_id", response.json())
        self.assertFalse(HostingRequest.objects.exists())

    def test_short_subdomain_is_rejected_before_storage(self):
        identifier = str(uuid4())
        payload = {
            "request_id": identifier, "service_name": "테스트", "subdomain": "ab",
            "web_server": "nginx", "site_type": "grav", "content": {},
        }
        response = self.client.post(
            reverse("hosting-request-create"), json.dumps(payload), content_type="application/json",
            HTTP_AUTHORIZATION="Bearer test-only", HTTP_IDEMPOTENCY_KEY=identifier,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("subdomain", response.json())
        self.assertFalse(HostingRequest.objects.exists())


@patch.dict("os.environ", INTERNAL_API_TOKEN="test-only")
class DeletionRequestTests(TestCase):
    def setUp(self):
        self.hosting = HostingRequest.objects.create(
            request_id=uuid4(), service_name="테스트", subdomain="example",
        )
        self.url = reverse("hosting-deletion-request", args=[self.hosting.pk])
        self.headers = {
            "HTTP_AUTHORIZATION": "Bearer test-only",
            "HTTP_IDEMPOTENCY_KEY": f"delete:{self.hosting.pk}",
        }

    def test_repeated_request_preserves_first_receipt(self):
        first = self.client.post(self.url, **self.headers)
        repeated = self.client.post(self.url, **self.headers)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(first.json(), repeated.json())
        self.hosting.refresh_from_db()
        self.assertEqual(first.json()["deletion_requested_at"], self.hosting.deletion_requested_at.isoformat())
        self.assertEqual(self.hosting.status, "pending_approval")

    def test_reject_invalid_token_and_key(self):
        self.assertEqual(self.client.post(self.url, HTTP_IDEMPOTENCY_KEY=f"delete:{self.hosting.pk}").status_code, 403)
        self.assertEqual(self.client.post(self.url, HTTP_AUTHORIZATION="Bearer test-only").status_code, 400)
        self.hosting.refresh_from_db()
        self.assertIsNone(self.hosting.deletion_requested_at)
