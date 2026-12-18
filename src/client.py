from __future__ import annotations

import os
import re
import time
import uuid
from datetime import datetime
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()
BASE_URL = os.getenv("VIGIL_BASE_URL", "https://vigil-sandbox.vigil-qa-sandbox.workers.dev").rstrip("/")
KEY = os.getenv("VIGIL_CANDIDATE_KEY", "").strip()

_DEFAULT_MIN_INTERVAL_SECONDS = 1.05
_LAST_REQUEST_AT: float | None = None


def _parse_utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def reset_pacing() -> None:
    """Reset module-level request pacing timestamp (primarily for unit tests)."""
    global _LAST_REQUEST_AT
    _LAST_REQUEST_AT = None


class VigilClient:
    def __init__(
        self,
        sim_time: str,
        version: str = "4.2.0",
        device_id: str = "laptop-A",
        min_interval: float = _DEFAULT_MIN_INTERVAL_SECONDS,
    ):
        if not KEY or KEY == "PASTE_YOUR_PERSONAL_KEY_HERE":
            raise RuntimeError("Set your personal VIGIL_CANDIDATE_KEY in .env first.")
        self.sim_time = sim_time
        self.version = version
        self.device_id = device_id
        self.min_interval = min_interval
        self.session = requests.Session()
        self.session_token: str | None = None
        self.last_request: dict[str, Any] | None = None

    def set_time(self, sim_time: str) -> None:
        if _parse_utc(sim_time) < _parse_utc(self.sim_time):
            raise ValueError(f"X-Sim-Time cannot move backwards: {sim_time} < {self.sim_time}; reset first")
        self.sim_time = sim_time

    def _pace(self) -> None:
        """Enforce ~1 req/s sandbox pacing across all outgoing HTTP calls."""
        global _LAST_REQUEST_AT
        if self.min_interval <= 0 or _LAST_REQUEST_AT is None:
            return
        elapsed = time.monotonic() - _LAST_REQUEST_AT
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)

    def _send(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str],
        body: dict[str, Any] | None,
        sim_time: str,
    ) -> tuple[int, dict[str, Any] | str]:
        global _LAST_REQUEST_AT
        url = BASE_URL + path
        safe_headers = {
            k: ("<redacted>" if k.lower() in {"x-candidate-key", "authorization", "idempotency-key"} else v)
            for k, v in headers.items()
        }
        for attempt in range(2):
            self._pace()
            try:
                resp = self.session.request(method, url, headers=headers, json=body, timeout=25)
                try:
                    data = resp.json()
                except ValueError:
                    data = resp.text
                self.last_request = {
                    "method": method,
                    "path": path,
                    "x_sim_time": sim_time,
                    "headers": safe_headers,
                    "body": body,
                    "status": resp.status_code,
                    "response": redact(data),
                }
                return resp.status_code, data
            except requests.ConnectionError as exc:
                self.last_request = {
                    "method": method,
                    "path": path,
                    "x_sim_time": sim_time,
                    "headers": safe_headers,
                    "body": body,
                    "network_error": str(exc),
                }
                if attempt == 0:
                    continue
                raise
            except requests.RequestException as exc:
                self.last_request = {
                    "method": method,
                    "path": path,
                    "x_sim_time": sim_time,
                    "headers": safe_headers,
                    "body": body,
                    "network_error": str(exc),
                }
                raise
            finally:
                _LAST_REQUEST_AT = time.monotonic()

    def request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        auth: bool = False,
        device: bool = False,
        idempotency: bool = False,
        sim_time: str | None = None,
    ) -> tuple[int, dict[str, Any] | str]:
        if sim_time:
            self.set_time(sim_time)
        headers = {
            "X-Candidate-Key": KEY,
            "X-Sim-Time": self.sim_time,
            "Content-Type": "application/json",
        }
        if auth:
            if not self.session_token:
                raise RuntimeError("No session token. Call login() first.")
            headers["Authorization"] = f"Bearer {self.session_token}"
            headers["X-Client-Version"] = self.version
        elif path.startswith("/v2/"):
            headers["X-Client-Version"] = self.version
        if device:
            headers["X-Device-Id"] = self.device_id
        if idempotency:
            headers["Idempotency-Key"] = str(uuid.uuid4())
        return self._send(method, path, headers=headers, body=body, sim_time=self.sim_time)

    def reset(self) -> tuple[int, dict[str, Any] | str]:
        return self.request("POST", "/sandbox/reset")

    def login(self, candidate_id: str, sim_time: str) -> tuple[int, dict[str, Any] | str]:
        status, data = self.request("POST", "/sandbox/session", body={"candidate_id": candidate_id}, sim_time=sim_time)
        if status in (200, 201) and isinstance(data, dict):
            self.session_token = data.get("session_token")
        return status, data

    def join(
        self,
        candidate_id: str,
        sim_time: str,
        *,
        idempotency_key: str | None = None,
        os_name: str = "windows",
        fingerprint: str = "a3f9c1e7",
        recording_consent: bool = True,
    ) -> tuple[int, dict[str, Any] | str]:
        headers_key = idempotency_key or str(uuid.uuid4())
        if not self.session_token:
            raise RuntimeError("Login first")
        self.set_time(sim_time)
        headers = {
            "X-Candidate-Key": KEY,
            "X-Sim-Time": sim_time,
            "Authorization": f"Bearer {self.session_token}",
            "X-Client-Version": self.version,
            "X-Device-Id": self.device_id,
            "Idempotency-Key": headers_key,
            "Content-Type": "application/json",
        }
        body = {
            "candidate_id": candidate_id,
            "device": {"os": os_name, "fingerprint": fingerprint},
            "consent": {"recording": recording_consent},
        }
        return self._send("POST", "/v2/exams/MOCK-101/attempts", headers=headers, body=body, sim_time=sim_time)

    def api(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        sim_time: str | None = None,
        device: bool = False,
        device_id: str | None = None,
    ) -> tuple[int, dict[str, Any] | str]:
        original = self.device_id
        if device_id is not None:
            self.device_id = device_id
        try:
            return self.request(method, path, body=body, auth=True, device=device, sim_time=sim_time)
        finally:
            self.device_id = original


def redact(value: Any) -> Any:
    """Redact credentials/tokens recursively before persisting evidence."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if re.search(r"(token|candidate.?key|authorization|secret)", k, re.I):
                out[k] = "<redacted>"
            else:
                out[k] = redact(v)
        return out
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value
