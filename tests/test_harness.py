from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from src import client as client_mod
from src import runner


class TestClientAndRedaction(unittest.TestCase):
    def test_redact_nested_secrets(self):
        payload = {
            "session_token": "sec-123",
            "rejoin_token": "rjt-456",
            "nested": {"X-Candidate-Key": "k-789", "ok": "visible"},
            "items": [{"authorization": "Bearer x"}],
        }
        out = client_mod.redact(payload)
        self.assertEqual(out["session_token"], "<redacted>")
        self.assertEqual(out["rejoin_token"], "<redacted>")
        self.assertEqual(out["nested"]["X-Candidate-Key"], "<redacted>")
        self.assertEqual(out["nested"]["ok"], "visible")
        self.assertEqual(out["items"][0]["authorization"], "<redacted>")

    def test_set_time_handles_milliseconds_and_rejects_backwards(self):
        with patch.object(client_mod, "KEY", "test-key"):
            c = client_mod.VigilClient("2027-01-20T05:00:30Z")
            # Same instant with .000Z must NOT raise backwards-time error
            c.set_time("2027-01-20T05:00:30.000Z")
            with self.assertRaises(ValueError):
                c.set_time("2027-01-20T05:00:29Z")


class TestRunnerScenariosMocked(unittest.TestCase):
    def _mock_client(self, responses):
        mock_c = MagicMock()
        mock_c.session_token = "tok"
        mock_c.last_request = {"method": "POST", "path": "/mock", "x_sim_time": "2027-01-20T04:25:00Z"}
        mock_c.reset.return_value = (200, {"ok": True})
        mock_c.login.return_value = (201, {"session_token": "tok"})
        mock_c.join.side_effect = responses.get("join", [(201, {"attempt_id": "att_1", "rejoin_token": "rjt_1", "ends_at": "2027-01-20T05:30:00Z"})])
        mock_c.api.side_effect = responses.get("api", [])
        return mock_c

    def test_tc03_exclusive_upper_boundary(self):
        mock_c = self._mock_client({"join": [(403, {"error": {"code": "JOIN_WINDOW_CLOSED"}})]})
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC03")
        self.assertEqual(res["result"], "PASS")

    def test_tc04_fixed_end(self):
        mock_c = self._mock_client({"join": [(201, {"clock_started_at": "2027-01-20T04:42:00Z", "ends_at": "2027-01-20T05:30:00Z"})]})
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC04")
        self.assertEqual(res["result"], "PASS")

    def test_tc05_idempotent_retry(self):
        mock_c = self._mock_client({
            "join": [
                (201, {"attempt_id": "att_1", "rejoin_token": "rjt_1"}),
                (200, {"attempt_id": "att_1", "rejoin_token": "rjt_1"}),
            ]
        })
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC05")
        self.assertEqual(res["result"], "PASS")

    def test_tc13_device_mismatch_unchanged_state(self):
        mock_c = self._mock_client({
            "api": [
                (200, {"last_heartbeat": "2027-01-20T04:50:00Z"}),
                (403, {"error": {"code": "DEVICE_MISMATCH"}}),
                (200, {"state": "DISCONNECTED", "rejoin_count": 0, "rejoins_remaining": 3}),
            ]
        })
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC13")
        self.assertEqual(res["result"], "PASS")

    def test_tc19_marked_unclear(self):
        mock_c = self._mock_client({
            "api": [
                (200, {"last_heartbeat": "2027-01-20T05:00:00Z"}),
                (200, {"accepted": True}),
            ]
        })
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC19")
        self.assertEqual(res["result"], "UNCLEAR")


if __name__ == "__main__":
    unittest.main()
