from __future__ import annotations

import argparse
import csv
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .client import VigilClient, redact

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(exist_ok=True)

# IST -> UTC: subtract 5h30m. Assignment date is 20 Jan 2027.
T = {
    "0830": "2027-01-20T03:00:00Z",
    "0900": "2027-01-20T03:30:00Z",
    "0945": "2027-01-20T04:15:00Z",
    "0955": "2027-01-20T04:25:00Z",
    "1000": "2027-01-20T04:30:00Z",
    "1010": "2027-01-20T04:40:00Z",
    "1012": "2027-01-20T04:42:00Z",
    "1015": "2027-01-20T04:45:00Z",
    "1017": "2027-01-20T04:47:00Z",
    "1018": "2027-01-20T04:48:00Z",
    "1020": "2027-01-20T04:50:00Z",
    "102010": "2027-01-20T04:50:10Z",
    "102012": "2027-01-20T04:50:12Z",
    "102020": "2027-01-20T04:50:20Z",
    "102025": "2027-01-20T04:50:25Z",
    "102030": "2027-01-20T04:50:30Z",
    "102040": "2027-01-20T04:50:40Z",
    "102130": "2027-01-20T04:51:30Z",
    "1022": "2027-01-20T04:52:00Z",
    "102204": "2027-01-20T04:52:04Z",
    "1023": "2027-01-20T04:53:00Z",
    "1024": "2027-01-20T04:54:00Z",
    "1025": "2027-01-20T04:55:00Z",
    "102505": "2027-01-20T04:55:05Z",
    "102530": "2027-01-20T04:55:30Z",
    "102532": "2027-01-20T04:55:32Z",
    "1026": "2027-01-20T04:56:00Z",
    "1028": "2027-01-20T04:58:00Z",
    "1029": "2027-01-20T04:59:00Z",
    "1030": "2027-01-20T05:00:00Z",
    "103030ms": "2027-01-20T05:00:30.000Z",
    "1031": "2027-01-20T05:01:00Z",
    "1035": "2027-01-20T05:05:00Z",
    "103510": "2027-01-20T05:05:10Z",
    "1036": "2027-01-20T05:06:00Z",
    "1038": "2027-01-20T05:08:00Z",
    "1040": "2027-01-20T05:10:00Z",
    "1042": "2027-01-20T05:12:00Z",
    "1044": "2027-01-20T05:14:00Z",
    "104630": "2027-01-20T05:16:30Z",
    "1058": "2027-01-20T05:28:00Z",
    "1100": "2027-01-20T05:30:00Z",
    "110020": "2027-01-20T05:30:20Z",
}

CORE_CASES = ["TC03", "TC04", "TC05", "TC06", "TC08", "TC13"]
ALL_CASES = [
    "TC01", "TC02", "TC03", "TC04", "TC05", "TC06", "TC07", "TC08",
    "TC09", "TC10", "TC11", "TC12", "TC13", "TC14", "TC15", "TC16",
    "TC18", "TC19", "TC20", "TC21", "TC22", "TC23",
]

DEFAULT_DEVICE = {"os": "windows", "fingerprint": "a3f9c1e7"}


def record(case: str, status: int, data: Any, expected: str, result: str, notes: str = "") -> dict[str, Any]:
    return {
        "case": case,
        "actual_status": status,
        "actual_response": redact(data),
        "expected": expected,
        "result": result,
        "notes": notes,
    }


def _err_code(data: Any) -> str | None:
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            return err.get("code")
    return None


def _err_state(data: Any) -> str | None:
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            details = err.get("details")
            if isinstance(details, dict):
                return details.get("state")
    return None


def _step(c: VigilClient, rows: list[dict[str, Any]], method: str, path: str, **kwargs) -> tuple[int, Any]:
    s, d = c.api(method, path, **kwargs)
    rows.append({"request": c.last_request, "status": s, "response": redact(d)})
    return s, d


def _setup_attempt(
    case: str,
    *,
    login_time: str = T["0900"],
    join_time: str = T["0955"],
    version: str = "4.2.0",
    os_name: str = "windows",
) -> tuple[VigilClient | None, dict[str, Any] | None, list[dict[str, Any]], dict[str, Any] | None]:
    rows: list[dict[str, Any]] = []
    c = VigilClient(login_time, version=version)
    s, d = c.reset()
    rows.append({"request": c.last_request, "status": s, "response": redact(d)})
    s, d = c.login("C-1", login_time)
    rows.append({"request": c.last_request, "status": s, "response": redact(d)})
    if s not in (200, 201) or not c.session_token:
        return None, None, rows, record(case, s, d, "Sandbox login succeeds", "BLOCKED", "Login/setup failed")

    s, d = c.join("C-1", join_time, os_name=os_name)
    rows.append({"request": c.last_request, "status": s, "response": redact(d)})
    if s != 201 or not isinstance(d, dict) or "attempt_id" not in d:
        return None, None, rows, record(case, s, d, "Join setup returns 201", "BLOCKED", "Join setup failed")
    return c, d, rows, None


def scenario(case: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if case == "TC17":
        return record(case, 0, {}, "Measurable acceptance criteria", "BLOCKED", "WEAK case: slow network / graceful / no data lost cannot be measured via API."), []

    if case in ("TC03", "TC04", "TC05"):
        rows: list[dict[str, Any]] = []
        c = VigilClient(T["0900"])
        s, d = c.reset()
        rows.append({"request": c.last_request, "status": s, "response": redact(d)})
        s, d = c.login("C-1", T["0900"])
        rows.append({"request": c.last_request, "status": s, "response": redact(d)})
        if s not in (200, 201) or not c.session_token:
            return record(case, s, d, "Sandbox login succeeds", "BLOCKED", "Login/setup failed"), rows

        if case == "TC03":
            s, d = c.join("C-1", T["1015"])
            rows.append({"request": c.last_request, "status": s, "response": redact(d)})
            ok = s == 403 and _err_code(d) == "JOIN_WINDOW_CLOSED"
            exp = "403 JOIN_WINDOW_CLOSED at 10:15:00 IST (exclusive upper join boundary)"
            return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

        if case == "TC04":
            s, d = c.join("C-1", T["1012"])
            rows.append({"request": c.last_request, "status": s, "response": redact(d)})
            ok = (
                s == 201
                and isinstance(d, dict)
                and d.get("clock_started_at") == "2027-01-20T04:42:00Z"
                and d.get("ends_at") == "2027-01-20T05:30:00Z"
            )
            exp = "201; clock_started_at 04:42:00Z; FIXED_END ends_at 05:30:00Z (11:00 IST)"
            return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

        key = str(uuid.uuid4())
        s1, d1 = c.join("C-1", T["0955"], idempotency_key=key)
        rows.append({"request": c.last_request, "status": s1, "response": redact(d1)})
        s2, d2 = c.join("C-1", T["0955"], idempotency_key=key)
        rows.append({"request": c.last_request, "status": s2, "response": redact(d2)})
        ok = (
            s1 == 201
            and s2 == 200
            and isinstance(d1, dict)
            and isinstance(d2, dict)
            and d1.get("attempt_id") == d2.get("attempt_id")
        )
        exp = "First join 201; identical retry with same UUID/body within 24h returns 200 and same attempt_id"
        return record(case, s2, d2, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC15":
        c, join_data, rows, err = _setup_attempt(case, login_time=T["0830"], join_time=T["0955"])
        if err or not c or not join_data:
            return err or record(case, 0, {}, "", "BLOCKED"), rows
        aid, token = join_data["attempt_id"], join_data["rejoin_token"]
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1029"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["1031"], device=True,
        )
        ok = s == 200 and isinstance(d, dict) and d.get("state") == "ACTIVE" and bool(d.get("session_token"))
        exp = "200 ACTIVE with fresh session_token when session token expired (05:00Z) and rejoin_token valid"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    version = "4.1.3" if case == "TC07" else "4.2.0"
    os_name = "macos" if case == "TC02" else "windows"
    c, join_data, rows, err = _setup_attempt(case, version=version, os_name=os_name)
    if err or not c or not join_data:
        return err or record(case, 0, {}, "", "BLOCKED"), rows
    aid = join_data["attempt_id"]
    token = join_data["rejoin_token"]

    if case in ("TC01", "TC02"):
        rejoin_time = T["1022"] if case == "TC01" else T["102130"]
        dev = DEFAULT_DEVICE if case == "TC01" else {"os": "macos", "fingerprint": "a3f9c1e7"}
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": dev},
            sim_time=rejoin_time, device=True,
        )
        ok = (
            s == 200
            and isinstance(d, dict)
            and d.get("state") == "ACTIVE"
            and d.get("rejoin_count") == 1
            and d.get("rejoins_remaining") == 2
            and d.get("ends_at") == "2027-01-20T05:30:00Z"
            and d.get("rejoin_token") not in (None, token)
        )
        exp = "200 ACTIVE; rejoin_count 1; rejoins_remaining 2; ends_at unchanged; new rejoin_token"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC06":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1030"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["103510"], device=True,
        )
        ok = s == 200 and isinstance(d, dict) and d.get("state") == "ACTIVE" and d.get("rejoin_count") == 1
        exp = "200 ACTIVE; rejoin_count 1. Window starts from DISCONNECTED mark (10:30:30), not last heartbeat."
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC07":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1040"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["1044"], device=True,
        )
        ok = s == 409 and _err_code(d) == "ATTEMPT_CLOSED" and _err_state(d) == "AUTO_SUBMITTED"
        exp = "409 ATTEMPT_CLOSED (details.state AUTO_SUBMITTED); 4.1.3 window is 120s from 10:40:45"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC08":
        before = join_data.get("ends_at")
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["1023"], device=True,
        )
        ok = s == 200 and isinstance(d, dict) and d.get("ends_at") == before
        exp = f"200; ends_at remains {before}; disconnected time is not refunded"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC09":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s1, d1 = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["1022"], device=True,
        )
        if s1 != 200:
            return record(case, s1, d1, "First rejoin 200", "BLOCKED", "First rejoin failed"), rows
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1024"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["1025"], device=True,
        )
        ok = s == 401 and _err_code(d) == "REJOIN_TOKEN_INVALID"
        exp = "401 REJOIN_TOKEN_INVALID when reusing rotated token outside 10s replay-safe window"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC10":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s1, d1 = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["1022"], device=True,
        )
        s2, d2 = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["102204"], device=True,
        )
        ok = (
            s1 == 200
            and s2 == 200
            and isinstance(d1, dict)
            and isinstance(d2, dict)
            and d2.get("rejoin_count") == d1.get("rejoin_count") == 1
            and d2.get("rejoin_token") == d1.get("rejoin_token")
        )
        exp = "200 with same response and rejoin_count 1 within 10s replay-safe window"
        return record(case, s2, d2, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC11":
        cur_tok = token
        for down_t, up_t in [(T["1010"], T["1012"]), (T["1015"], T["1017"]), (T["1020"], T["1022"])]:
            _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=down_t)
            s_r, d_r = _step(
                c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
                body={"rejoin_token": cur_tok, "device": DEFAULT_DEVICE},
                sim_time=up_t, device=True,
            )
            if s_r != 200 or not isinstance(d_r, dict):
                return record(case, s_r, d_r, "Setup 3 rejoins", "BLOCKED", "Failed reaching rejoin_count 3"), rows
            cur_tok = d_r["rejoin_token"]

        _step(c, rows, "POST", f"/sandbox/proctor/attempts/{aid}/force-reconnect", sim_time=T["1025"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": cur_tok, "device": DEFAULT_DEVICE},
            sim_time=T["102505"], device=True,
        )
        ok = s == 200 and isinstance(d, dict) and d.get("state") == "ACTIVE" and d.get("rejoin_count") == 3
        exp = "200 ACTIVE; rejoin_count stays 3 after proctor force-reconnect"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC12":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["102012"], device=True,
        )
        ok = (
            s == 200
            and isinstance(d, dict)
            and d.get("state") == "ACTIVE"
            and d.get("rejoin_count") == 0
            and d.get("rejoin_token") not in (None, token)
        )
        exp = "200 ACTIVE; rejoin_count stays 0 (resume before 30s DISCONNECTED mark); new token issued"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC13":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": {"os": "windows", "fingerprint": "DIFFERENT-DEVICE"}},
            sim_time=T["1022"], device=True, device_id="laptop-B",
        )
        _, obs = _step(c, rows, "GET", f"/sandbox/attempts/{aid}", sim_time=T["1022"])
        unchanged = isinstance(obs, dict) and obs.get("state") == "DISCONNECTED" and obs.get("rejoin_count") == 0
        ok = s == 403 and _err_code(d) == "DEVICE_MISMATCH" and unchanged
        exp = "403 DEVICE_MISMATCH; state remains DISCONNECTED; rejoin_count and rejoins_remaining unchanged"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC14":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/heartbeat",
            body={"seq": 1, "sent_at": T["102040"]},
            sim_time=T["102040"],
        )
        ok = s == 409 and _err_code(d) == "RESUME_REQUIRED"
        exp = "409 RESUME_REQUIRED; heartbeat after 40s (>30s threshold) cannot reactivate attempt"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC16":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1058"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["110020"], device=True,
        )
        ok = s == 409 and _err_code(d) == "ATTEMPT_CLOSED" and _err_state(d) == "AUTO_SUBMITTED"
        exp = "409 ATTEMPT_CLOSED (details.state AUTO_SUBMITTED); ends_at 11:00 IST wins over open window"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC18":
        cur_tok = token
        for down_t, up_t in [(T["1010"], T["1012"]), (T["1015"], T["1017"]), (T["1020"], T["1022"])]:
            _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=down_t)
            s_r, d_r = _step(
                c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
                body={"rejoin_token": cur_tok, "device": DEFAULT_DEVICE},
                sim_time=up_t, device=True,
            )
            if s_r != 200 or not isinstance(d_r, dict):
                return record(case, s_r, d_r, "Setup 3 rejoins", "BLOCKED", "Failed reaching rejoin_count 3"), rows
            cur_tok = d_r["rejoin_token"]

        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1038"])
        s_lock, d_lock = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": cur_tok, "device": DEFAULT_DEVICE},
            sim_time=T["1040"], device=True,
        )
        if s_lock != 423:
            return record(case, s_lock, d_lock, "423 ATTEMPT_LOCKED setup", "BLOCKED", "Attempt did not lock on 4th rejoin"), rows

        _step(c, rows, "POST", f"/sandbox/proctor/attempts/{aid}/unlock", sim_time=T["1042"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": cur_tok, "device": DEFAULT_DEVICE},
            sim_time=T["104630"], device=True,
        )
        ok = s == 200 and isinstance(d, dict) and d.get("state") == "ACTIVE" and d.get("rejoins_remaining") == 0
        exp = "200 ACTIVE; rejoins_remaining 0 after proctor unlock and rejoin within restarted 300s window"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC19":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1030"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/heartbeat",
            body={"seq": 1, "sent_at": T["103030ms"]},
            sim_time=T["103030ms"],
        )
        exp = "UNCLEAR in spec: exact 30.000s boundary (< vs <= threshold) is not defined in 2.3.2-2.3.3"
        return record(case, s, d, exp, "UNCLEAR", "Spec does not define exact threshold tie-breaking."), rows

    if case == "TC20":
        _step(c, rows, "POST", f"/sandbox/proctor/attempts/{aid}/approve-device", sim_time=T["1018"])
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s1, d1 = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["1022"], device=True, device_id="laptop-A",
        )
        if s1 != 200 or not isinstance(d1, dict):
            return record(case, s1, d1, "First rejoin from laptop-A 200", "BLOCKED", "First rejoin failed"), rows
        tok2 = d1["rejoin_token"]
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1024"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": tok2, "device": {"os": "windows", "fingerprint": "b2c3d4e5"}},
            sim_time=T["1026"], device=True, device_id="laptop-B",
        )
        exp = "UNCLEAR in spec (2.4): does not define whether a rejoin from original X-Device-Id consumes the one-time approval"
        return record(
            case, s, d, exp, "UNCLEAR",
            "Spec 2.4 says 'Lets the next rejoin come from a different X-Device-Id. Applies once.' without defining original-device consumption.",
        ), rows

    if case == "TC21":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s1, d1 = _step(c, rows, "POST", f"/v2/attempts/{aid}/heartbeat", body={"seq": 1, "sent_at": T["102010"]}, sim_time=T["102010"])
        s2, d2 = _step(c, rows, "POST", f"/v2/attempts/{aid}/heartbeat", body={"seq": 1, "sent_at": T["102020"]}, sim_time=T["102020"])
        s3, d3 = _step(c, rows, "POST", f"/v2/attempts/{aid}/heartbeat", body={"seq": 0, "sent_at": T["102025"]}, sim_time=T["102025"])
        ok = (
            s1 == 200 and isinstance(d1, dict) and d1.get("accepted") is True
            and s2 == 200 and isinstance(d2, dict) and d2.get("accepted") is False
            and s3 == 200 and isinstance(d3, dict) and d3.get("accepted") is False
        )
        exp = "seq 1 accepted: true; duplicate seq 1 and lower seq 0 return 200 with accepted: false"
        return record(case, s3, d3, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC22":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1020"])
        s_edge, d_edge = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["102530"], device=True,
        )
        c2, j2, rows2, err2 = _setup_attempt(case)
        rows.extend(rows2)
        if err2 or not c2 or not j2:
            return err2 or record(case, 0, {}, "", "BLOCKED"), rows
        aid2, tok2 = j2["attempt_id"], j2["rejoin_token"]
        _step(c2, rows, "POST", f"/sandbox/attempts/{aid2}/network-down", sim_time=T["1020"])
        s_after, d_after = _step(
            c2, rows, "POST", f"/v2/attempts/{aid2}/rejoin",
            body={"rejoin_token": tok2, "device": DEFAULT_DEVICE},
            sim_time=T["102532"], device=True,
        )
        ok = (
            s_edge == 200 and isinstance(d_edge, dict) and d_edge.get("state") == "ACTIVE"
            and s_after == 409 and _err_code(d_after) == "ATTEMPT_CLOSED" and _err_state(d_after) == "AUTO_SUBMITTED"
        )
        exp = "At exact 300s end (10:25:30): 200 ACTIVE; after window expiry (10:25:32): 409 ATTEMPT_CLOSED AUTO_SUBMITTED"
        return record(case, s_after, {"at_end": d_edge, "after_end": d_after}, exp, "PASS" if ok else "FAIL"), rows

    if case == "TC23":
        _step(c, rows, "POST", f"/sandbox/attempts/{aid}/network-down", sim_time=T["1058"])
        s, d = _step(
            c, rows, "POST", f"/v2/attempts/{aid}/rejoin",
            body={"rejoin_token": token, "device": DEFAULT_DEVICE},
            sim_time=T["1100"], device=True,
        )
        ok = s == 409 and _err_code(d) == "ATTEMPT_CLOSED" and _err_state(d) == "AUTO_SUBMITTED"
        exp = "409 ATTEMPT_CLOSED (details.state AUTO_SUBMITTED) at exact ends_at (11:00:00 IST)"
        return record(case, s, d, exp, "PASS" if ok else "FAIL"), rows

    raise ValueError(f"Unknown scenario: {case}")


def _write_markdown_reports(stamp: str, results: list[dict[str, Any]], evidence: list[dict[str, Any]]) -> tuple[Path, Path]:
    ev_by_case: dict[str, list[dict[str, Any]]] = {}
    for row in evidence:
        ev_by_case.setdefault(row["case"], []).append(row)

    part_b = OUT / f"part-b-table-{stamp}.md"
    lines_b = [
        "# Part B — Generated Sandbox Results",
        "",
        "| Case | Requests you sent (method, path, X-Sim-Time) | Expected, from the spec | Actual status and key fields | Pass / Fail / Blocked / Unclear |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        cid = r["case"]
        reqs = "; ".join(
            f"{e['request']['method']} {e['request']['path']} @ {e['request']['x_sim_time']}"
            for e in ev_by_case.get(cid, []) if e.get("request")
        )
        resp_str = json.dumps(r.get("actual_response", {}), ensure_ascii=False)
        actual = f"{r.get('actual_status', '')} {resp_str}".strip()
        lines_b.append(f"| {cid} | {reqs} | {r.get('expected', '')} | `{actual}` | {r.get('result', '')} |")
    part_b.write_text("\n".join(lines_b) + "\n", encoding="utf-8")

    part_c = OUT / f"part-c-draft-{stamp}.md"
    failed = [r for r in results if r["result"] == "FAIL"]
    lines_c = ["# Part C — Bug Report Drafts (from actual sandbox failures)", ""]
    if not failed:
        lines_c.append("No FAIL results observed in this run. Follow Section 5 to write one report for the highest-risk passing test.")
    else:
        for r in failed:
            cid = r["case"]
            lines_c.extend([
                f"## Bug Report — {cid}",
                f"- **Title:** {cid} mismatch against Vigil v1.4 spec",
                "- **Environment and preconditions:** Sandbox (`MOCK-101`), see steps below.",
                "- **Steps to reproduce:**",
            ])
            for idx, e in enumerate(ev_by_case.get(cid, []), start=1):
                req = e.get("request") or {}
                lines_c.append(f"  {idx}. `{req.get('method')} {req.get('path')}` (`X-Sim-Time: {req.get('x_sim_time')}`)")
            lines_c.extend([
                f"- **Expected result:** {r.get('expected')}",
                f"- **Actual result:** `{r.get('actual_status')}` `{json.dumps(r.get('actual_response'), ensure_ascii=False)}`",
                "- **Severity:** [Assign Critical / High / Medium / Low with 1-2 sentences]",
                f"- **Evidence:** `results/run-{stamp}.json` (`case: {cid}`)",
                "",
            ])
    part_c.write_text("\n".join(lines_c) + "\n", encoding="utf-8")
    return part_b, part_c


def main():
    p = argparse.ArgumentParser(description="Run selected Vigil sandbox QA scenarios")
    p.add_argument("--list", action="store_true")
    p.add_argument("--case", choices=ALL_CASES + ["TC17"])
    p.add_argument("--suite", choices=["core", "all"])
    a = p.parse_args()
    if a.list:
        print("Core:", ", ".join(CORE_CASES))
        print("All :", ", ".join(ALL_CASES))
        return
    if a.suite == "core":
        cases = CORE_CASES
    elif a.suite == "all":
        cases = ALL_CASES
    elif a.case:
        cases = [a.case]
    else:
        p.error("Choose --list, --case ID, --suite core, or --suite all")

    all_results: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    for case in cases:
        try:
            result, reqs = scenario(case)
        except Exception as exc:
            result = {
                "case": case,
                "actual_status": 0,
                "actual_response": {},
                "expected": "",
                "result": "BLOCKED",
                "notes": f"Execution/setup error: {type(exc).__name__}: {exc}",
            }
            reqs = []
        all_results.append(result)
        evidence.extend({"case": case, **x} for x in reqs)
        print(f"{case}: {result['result']} — {result.get('notes', '')}")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    j = OUT / f"run-{stamp}.json"
    j.write_text(json.dumps({"results": all_results, "evidence": evidence}, indent=2), encoding="utf-8")
    f = OUT / f"run-{stamp}.csv"
    with f.open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=["case", "actual_status", "actual_response", "expected", "result", "notes"])
        w.writeheader()
        for r in all_results:
            w.writerow({**r, "actual_response": json.dumps(r.get("actual_response", {}), ensure_ascii=False)})
    part_b, part_c = _write_markdown_reports(stamp, all_results, evidence)
    print(f"Saved: {j}, {f}, {part_b}, {part_c}")


if __name__ == "__main__":
    main()
