from __future__ import annotations
import os, json, re, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import requests
from dotenv import load_dotenv

load_dotenv()
BASE_URL = os.getenv("VIGIL_BASE_URL", "https://vigil-sandbox.vigil-qa-sandbox.workers.dev").rstrip("/")
KEY = os.getenv("VIGIL_CANDIDATE_KEY", "").strip()

def _parse_utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


class VigilClient:
    def __init__(self, sim_time: str, version: str = "4.2.0", device_id: str = "laptop-A"):
        if not KEY or KEY == "PASTE_YOUR_PERSONAL_KEY_HERE":
            raise RuntimeError("Set your personal VIGIL_CANDIDATE_KEY in .env first.")
        self.sim_time = sim_time
        self.version = version
        self.device_id = device_id
        self.session = requests.Session()
        self.session_token: str | None = None
        self.last_request: dict[str, Any] | None = None

    def set_time(self, sim_time: str):
        if _parse_utc(sim_time) < _parse_utc(self.sim_time):
            raise ValueError(f"X-Sim-Time cannot move backwards: {sim_time} < {self.sim_time}; reset first")
        self.sim_time = sim_time

    def request(self, method: str, path: str, *, body: dict | None = None,
                auth: bool = False, device: bool = False, idempotency: bool = False,
                sim_time: str | None = None) -> tuple[int, dict[str, Any] | str]:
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
        url = BASE_URL + path
        safe_headers = {k: ("<redacted>" if k.lower() in {"x-candidate-key", "authorization"} else v) for k,v in headers.items()}
        try:
            resp = self.session.request(method, url, headers=headers, json=body, timeout=25)
            try: data = resp.json()
            except ValueError: data = resp.text
            self.last_request = {"method": method, "path": path, "x_sim_time": self.sim_time,
                                 "headers": safe_headers, "body": body, "status": resp.status_code,
                                 "response": redact(data)}
            return resp.status_code, data
        except requests.RequestException as exc:
            self.last_request = {"method": method, "path": path, "x_sim_time": self.sim_time,
                                 "headers": safe_headers, "body": body, "network_error": str(exc)}
            raise

    def reset(self):
        return self.request("POST", "/sandbox/reset")

    def login(self, candidate_id: str, sim_time: str):
        status, data = self.request("POST", "/sandbox/session", body={"candidate_id": candidate_id}, sim_time=sim_time)
        if status in (200, 201) and isinstance(data, dict):
            self.session_token = data.get("session_token")
        return status, data

    def join(self, candidate_id: str, sim_time: str, *, idempotency_key: str | None = None,
             os_name: str = "windows", fingerprint: str = "a3f9c1e7", recording_consent: bool = True):
        headers_key = idempotency_key or str(uuid.uuid4())
        # Dedicated implementation so a retry can deliberately reuse the same UUID.
        if not self.session_token: raise RuntimeError("Login first")
        headers = {"X-Candidate-Key": KEY, "X-Sim-Time": sim_time,
                   "Authorization": f"Bearer {self.session_token}", "X-Client-Version": self.version,
                   "X-Device-Id": self.device_id, "Idempotency-Key": headers_key,
                   "Content-Type": "application/json"}
        self.set_time(sim_time)
        body = {"candidate_id": candidate_id,
                "device": {"os": os_name, "fingerprint": fingerprint},
                "consent": {"recording": recording_consent}}
        resp = self.session.post(BASE_URL + "/v2/exams/MOCK-101/attempts", headers=headers, json=body, timeout=25)
        try: data = resp.json()
        except ValueError: data = resp.text
        self.last_request = {"method":"POST", "path":"/v2/exams/MOCK-101/attempts", "x_sim_time":sim_time,
                             "headers":{"X-Candidate-Key":"<redacted>","Authorization":"<redacted>",
                                        "X-Client-Version":self.version,"X-Device-Id":self.device_id,
                                        "Idempotency-Key":"<redacted>"}, "body":body,
                             "status":resp.status_code,"response":redact(data)}
        return resp.status_code, data

    def api(self, method: str, path: str, *, body=None, sim_time=None, device=False, device_id=None):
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
        for k,v in value.items():
            if re.search(r"(token|candidate.?key|authorization|secret)", k, re.I): out[k] = "<redacted>"
            else: out[k] = redact(v)
        return out
    if isinstance(value, list): return [redact(v) for v in value]
    return value
