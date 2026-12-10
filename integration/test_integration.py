import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from integration.app import app
from integration.provider import read_events, sample_result


class IntegrationCases(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {
            "TRAVELGUARD_DB_PATH": str(Path(directory) / "integration.sqlite3"),
            "TRAVELGUARD_TOOL_API_KEY": "local-test-key",
            "TRAVELGUARD_AGENTARTS_MODE": "fixture",
            "TRAVELGUARD_AGENTARTS_URL": "",
            "TRAVELGUARD_AGENTARTS_API_KEY": "",
        }))
        self.client = self.enterContext(TestClient(app))
        self.headers = {"X-Tool-Key": "local-test-key"}

    def call(self, scenario):
        return self.client.post(f"/api/agentarts/integration/{scenario}", headers=self.headers)

    def test_initial_plan_is_independently_validated_by_backend(self):
        response = self.call("plan")
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["source"], "fixture")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["total_cost_cny"], "80.00")
        self.assertEqual(result["remaining_cny"], "220.00")
        self.assertEqual(result["arrival_at_return_station"], "2026-11-28T16:10:00+08:00")
        self.assertEqual(result["draft_status"], "awaiting_user_confirmation")
        self.assertTrue(result["backend_checks"])

    def test_two_events_preserve_the_base_and_wait_for_inputs(self):
        response = self.call("replan")
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual((result["base_version"], result["event_ids"]), ("v1", ["E1", "E2"]))
        self.assertEqual((result["status"], result["candidate_count"]), ("UNKNOWN", 0))

    def test_missing_authentication_and_missing_cloud_setup_are_visible(self):
        self.assertEqual(self.client.post("/api/agentarts/integration/plan").status_code, 401)
        with patch.dict(os.environ, {"TRAVELGUARD_AGENTARTS_MODE": "cloud"}):
            self.assertEqual(self.call("plan").status_code, 503)

    def test_candidate_mismatch_cannot_be_presented_as_pass(self):
        def mismatched(scenario, query):
            sample = sample_result(scenario, query)
            sample["verify_result"]["option_id"] = "other-option"
            return sample

        with patch("integration.app.sample_result", side_effect=mismatched):
            self.assertEqual(self.call("plan").status_code, 502)

    def test_stream_keeps_business_reply_and_requires_completion(self):
        events = [
            {"event": "message", "data": {"node_id": "first", "text": "中间结果"}},
            {"event": "message", "data": {"node_id": "final", "reasoning_content": "过程文本", "text": '{"status":'}},
            {"event": "message", "data": {"node_id": "final", "text": '"PASS"}'}},
            {"event": "end"},
        ]
        lines = ["data: " + json.dumps(event) for event in events]
        self.assertEqual(read_events(lines, lambda body: "status" in body), {"status": "PASS"})
        with self.assertRaises(ValueError):
            read_events(lines[:-1], lambda body: "status" in body)
