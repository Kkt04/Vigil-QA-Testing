from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from src import client as client_mod
from src import runner


class TestClientAndRedaction(unittest.TestCase):
    def setUp(self):
        client_mod.reset_pacing()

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

    def test_set_time_handles_milliseconds_and_rejects_backwards_without_sleep(self):
        with patch.object(client_mod, "KEY", "test-key"), patch("src.client.time.sleep") as mock_sleep:
            c = client_mod.VigilClient("2027-01-20T05:00:30Z")
            c.set_time("2027-01-20T05:00:30.000Z")
            with self.assertRaises(ValueError):
                c.set_time("2027-01-20T05:00:29Z")
            mock_sleep.assert_not_called()

    def test_request_pacing_enforced_across_request_and_join_retries(self):
        fake_resp = MagicMock(status_code=200)
        fake_resp.json.return_value = {"attempt_id": "att_1", "session_token": "tok_1"}

        with (
            patch.object(client_mod, "KEY", "test-key"),
            patch("src.client.time.sleep") as mock_sleep,
            patch("src.client.time.monotonic", side_effect=[100.0, 100.2, 101.2, 101.5, 102.5]),
        ):
            c = client_mod.VigilClient("2027-01-20T04:25:00Z", min_interval=1.05)
            c.session.request = MagicMock(return_value=fake_resp)

            # First request: no previous request, should not sleep
            c.login("C-1", "2027-01-20T04:25:00Z")
            mock_sleep.assert_not_called()

            # Second request (join) 0.2s later: must sleep ~0.85s
            c.join("C-1", "2027-01-20T04:25:00Z", idempotency_key="k1")
            self.assertEqual(mock_sleep.call_count, 1)
            self.assertAlmostEqual(mock_sleep.call_args_list[0].args[0], 0.85, places=2)

            # Third request (retry join) 0.3s later: must sleep ~0.75s
            c.join("C-1", "2027-01-20T04:25:00Z", idempotency_key="k1")
            self.assertEqual(mock_sleep.call_count, 2)
            self.assertAlmostEqual(mock_sleep.call_args_list[1].args[0], 0.75, places=2)

    def test_request_pacing_skips_sleep_when_interval_elapsed(self):
        fake_resp = MagicMock(status_code=200)
        fake_resp.json.return_value = {"ok": True}

        with (
            patch.object(client_mod, "KEY", "test-key"),
            patch("src.client.time.sleep") as mock_sleep,
            patch("src.client.time.monotonic", side_effect=[10.0, 12.0, 12.0]),
        ):
            c = client_mod.VigilClient("2027-01-20T04:25:00Z", min_interval=1.05)
            c.session.request = MagicMock(return_value=fake_resp)
            c.reset()
            c.reset()
            mock_sleep.assert_not_called()

    def test_connection_error_retry_respects_pacing(self):
        fake_resp = MagicMock(status_code=200)
        fake_resp.json.return_value = {"ok": True}

        with (
            patch.object(client_mod, "KEY", "test-key"),
            patch("src.client.time.sleep") as mock_sleep,
            patch("src.client.time.monotonic", side_effect=[50.0, 50.1, 51.1]),
        ):
            c = client_mod.VigilClient("2027-01-20T04:25:00Z", min_interval=1.05)
            c.session.request = MagicMock(
                side_effect=[client_mod.requests.ConnectionError("reset by peer"), fake_resp]
            )
            status, data = c.reset()
            self.assertEqual(status, 200)
            self.assertEqual(data, {"ok": True})
            self.assertEqual(mock_sleep.call_count, 1)
            self.assertAlmostEqual(mock_sleep.call_args_list[0].args[0], 0.95, places=2)


class TestRunnerScenariosMocked(unittest.TestCase):
    def _mock_client(self, responses):
        mock_c = MagicMock()
        mock_c.session_token = "tok"
        mock_c.last_request = {"method": "POST", "path": "/mock", "x_sim_time": "2027-01-20T04:25:00Z"}
        mock_c.reset.return_value = (200, {"ok": True})
        mock_c.login.return_value = (201, {"session_token": "tok"})
        mock_c.join.side_effect = responses.get(
            "join",
            [(201, {"attempt_id": "att_1", "rejoin_token": "rjt_1", "ends_at": "2027-01-20T05:30:00Z"})],
        )
        mock_c.api.side_effect = responses.get("api", [])
        return mock_c

    def test_tc03_exclusive_upper_boundary(self):
        mock_c = self._mock_client({"join": [(403, {"error": {"code": "JOIN_WINDOW_CLOSED"}})]})
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC03")
        self.assertEqual(res["result"], "PASS")

    def test_tc04_fixed_end(self):
        mock_c = self._mock_client(
            {"join": [(201, {"clock_started_at": "2027-01-20T04:42:00Z", "ends_at": "2027-01-20T05:30:00Z"})]}
        )
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC04")
        self.assertEqual(res["result"], "PASS")

    def test_tc05_idempotent_retry(self):
        mock_c = self._mock_client(
            {
                "join": [
                    (201, {"attempt_id": "att_1", "rejoin_token": "rjt_1"}),
                    (200, {"attempt_id": "att_1", "rejoin_token": "rjt_1"}),
                ]
            }
        )
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC05")
        self.assertEqual(res["result"], "PASS")

    def test_tc13_device_mismatch_unchanged_state(self):
        mock_c = self._mock_client(
            {
                "api": [
                    (200, {"last_heartbeat": "2027-01-20T04:50:00Z"}),
                    (403, {"error": {"code": "DEVICE_MISMATCH"}}),
                    (200, {"state": "DISCONNECTED", "rejoin_count": 0, "rejoins_remaining": 3}),
                ]
            }
        )
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC13")
        self.assertEqual(res["result"], "PASS")

    def test_tc15_expired_session_token_rejoin_within_window(self):
        mock_c = self._mock_client(
            {
                "api": [
                    (200, {"last_heartbeat": "2027-01-20T04:59:00Z"}),
                    (200, {"state": "ACTIVE", "session_token": "fresh_tok", "rejoin_token": "rjt_2"}),
                ]
            }
        )
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC15")
        self.assertEqual(res["result"], "PASS")

    def test_tc19_marked_unclear(self):
        mock_c = self._mock_client(
            {
                "api": [
                    (200, {"last_heartbeat": "2027-01-20T05:00:00Z"}),
                    (200, {"accepted": True}),
                ]
            }
        )
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC19")
        self.assertEqual(res["result"], "UNCLEAR")

    def test_tc20_marked_unclear_spec_gap(self):
        mock_c = self._mock_client(
            {
                "api": [
                    (200, {"approved": True}),
                    (200, {"last_heartbeat": "2027-01-20T04:50:00Z"}),
                    (200, {"state": "ACTIVE", "rejoin_token": "rjt_2", "rejoin_count": 1}),
                    (200, {"last_heartbeat": "2027-01-20T04:54:00Z"}),
                    (403, {"error": {"code": "DEVICE_MISMATCH"}}),
                ]
            }
        )
        with patch.object(runner, "VigilClient", return_value=mock_c):
            res, _ = runner.scenario("TC20")
        self.assertEqual(res["result"], "UNCLEAR")


if __name__ == "__main__":
    unittest.main()
