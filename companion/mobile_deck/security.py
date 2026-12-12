"""Authentication, device revocation, rate limiting, and audit logging."""

from __future__ import annotations

import hmac
import json
import logging
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Deque, Optional

from .config import ConfigStore, PairedDevice, get_app_data_dir

logger = logging.getLogger("mobile_deck.security")


class SlidingWindowRateLimiter:
    """Per-device sliding-window rate limiter for executed actions."""

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._events: dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, device_id: str) -> bool:
        """Return True if device_id may execute another action right now."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._events[device_id]

        while bucket and bucket[0] < cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            return False

        bucket.append(now)
        return True


class ActionAuditLogger:
    """Appends structured JSON-line audit entries for every executed action."""

    def __init__(self, log_path: Optional[Path] = None) -> None:
        self.log_path = log_path or (get_app_data_dir() / "audit.log")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        *,
        device_id: str,
        button_id: str,
        action_type: str,
        trigger: str,
        ok: bool,
        error: Optional[str] = None,
    ) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "deviceId": device_id,
            "buttonId": button_id,
            "actionType": action_type,
            "trigger": trigger,
            "ok": ok,
            "error": error,
        }
        line = json.dumps(entry, separators=(",", ":"))
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        logger.info("action_audit %s", line)


class AuthService:
    """Verifies pairing tokens and tracks paired/revoked devices."""

    def __init__(self, store: ConfigStore) -> None:
        self.store = store

    def authenticate(
        self, token: str, device_id: str, device_name: Optional[str] = None
    ) -> tuple[bool, str]:
        """Validate token and ensure device_id is not revoked."""
        sec = self.store.config.security
        if not hmac.compare_digest(token, sec.pairingToken):
            return False, "Invalid pairing token"

        existing = next(
            (d for d in sec.pairedDevices if d.deviceId == device_id), None
        )
        if existing is not None:
            if existing.revoked:
                return False, "Device access has been revoked"
            if device_name and existing.deviceName != device_name:
                existing.deviceName = device_name
                self.store.save()
            return True, "Authenticated"

        sec.pairedDevices.append(
            PairedDevice(
                deviceId=device_id,
                deviceName=device_name,
                pairedAt=datetime.now(timezone.utc).isoformat(),
                revoked=False,
            )
        )
        self.store.save()
        return True, "Paired and authenticated"

    def revoke_device(self, device_id: str) -> bool:
        """Mark a paired device as revoked. Returns True if the device existed."""
        for device in self.store.config.security.pairedDevices:
            if device.deviceId == device_id:
                device.revoked = True
                self.store.save()
                return True
        return False
