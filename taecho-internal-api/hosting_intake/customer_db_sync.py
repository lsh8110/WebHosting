"""Update only operational columns of an existing external customer request."""
import os
import re
from uuid import UUID

from django.db import connections, transaction
from django.utils import timezone


class CustomerRequestMissing(LookupError):
    pass


class CustomerStatusConflict(ValueError):
    pass


TRANSITIONS = {
    "pending": {"submitted", "failed"},
    "submitted": {"approved", "creating", "failed", "deleting"},
    "approved": {"creating", "failed", "deleting"},
    "creating": {"deployed", "failed", "deleting"},
    "deployed": {"completed", "failed", "deleting"},
    "completed": {"deleting"},
    "failed": {"deleting"},
    "deleting": {"deleted", "delete_failed"},
    "delete_failed": {"deleting"},
    "deleted": set(),
}
TIMESTAMP_FIELDS = {
    "submitted": "submitted_at",
    "approved": "approved_at",
    "creating": "creating_at",
    "deployed": "deployed_at",
    "completed": "completed_at",
    "deleted": "deleted_at",
}
FAILURE_STATES = {"failed", "delete_failed"}
DOMAIN_PATTERN = re.compile(
    r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
)


def sync_customer_status(request_id, target, *, domain="", failure_message=""):
    """Commit a validated, idempotent state transition in the customer database."""
    identifier = UUID(str(request_id))
    rejected = target == "rejected"
    target = {"provisioning": "creating", "rejected": "failed"}.get(target, target)
    if target not in TRANSITIONS or target == "pending":
        raise ValueError("Unsupported status.")
    if target == "delete_failed" and not failure_message.strip():
        failure_message = "삭제 처리 중 오류가 발생했습니다."
    if target in FAILURE_STATES:
        failure_message = failure_message.strip()
        if not failure_message or len(failure_message) > 300:
            raise ValueError("A failure message of up to 300 characters is required.")
    elif failure_message:
        raise ValueError("Failure message is only accepted for failed requests.")
    if target == "completed":
        domain = domain.strip().lower()
        if not DOMAIN_PATTERN.fullmatch(domain):
            raise ValueError("A valid domain is required.")
    elif domain:
        raise ValueError("Domain is only accepted on completion.")

    connection = connections["customer"]
    identifier_value = str(identifier) if connection.features.has_native_uuid_field else identifier.hex
    table = connection.ops.quote_name("hosting_hostingrequest")
    lock = " FOR UPDATE" if connection.features.has_select_for_update else ""
    with transaction.atomic(using="customer"), connection.cursor() as cursor:
        cursor.execute(
            f"SELECT id, status, subdomain, domain, failure_message, deletion_requested_at FROM {table} "
            f"WHERE id = %s{lock}", [identifier_value]
        )
        row = cursor.fetchone()
        if row is None:
            raise CustomerRequestMissing("No matching customer hosting request.")
        _, current, subdomain, saved_domain, saved_failure, deletion_requested_at = row
        if target == "completed":
            base_domain = os.environ.get("HOSTING_BASE_DOMAIN", "").strip().strip(".").lower()
            if domain.split(".")[0] != subdomain.lower() or (
                base_domain and domain != f"{subdomain.lower()}.{base_domain}"
            ):
                raise CustomerStatusConflict("Domain does not match requested subdomain.")
        if target == current:
            if target == "completed" and saved_domain.lower() != domain:
                raise CustomerStatusConflict("Conflicting completed domain.")
            if target in FAILURE_STATES and saved_failure != failure_message:
                raise CustomerStatusConflict("Conflicting failure reason.")
            return current
        # An accepted intake may be retried after the deployment has advanced.
        if target == "submitted" and current != "pending":
            return current
        if target == "approved" and current in {"creating", "deployed", "completed"}:
            return current
        if rejected and current != "submitted":
            raise CustomerStatusConflict("Only a pending approval may be rejected.")
        if target == "deleting" and not deletion_requested_at:
            raise CustomerStatusConflict("A deletion request is required.")
        if target not in TRANSITIONS.get(current, set()):
            raise CustomerStatusConflict(f"Invalid transition: {current} -> {target}")

        now = connection.ops.adapt_datetimefield_value(timezone.now())
        updates = {"status": target, "updated_at": now}
        if target in TIMESTAMP_FIELDS:
            updates[TIMESTAMP_FIELDS[target]] = now
        if target == "completed":
            updates["domain"] = domain
        elif target in FAILURE_STATES:
            updates["failure_message"] = failure_message
        elif target == "deleting":
            updates["failure_message"] = ""
        assignments = ", ".join(f"{connection.ops.quote_name(field)} = %s" for field in updates)
        cursor.execute(
            f"UPDATE {table} SET {assignments} WHERE id = %s AND status = %s",
            [*updates.values(), identifier_value, current]
        )
        if cursor.rowcount != 1:
            raise CustomerStatusConflict("Concurrent state change. Retry the operation.")
        return target
