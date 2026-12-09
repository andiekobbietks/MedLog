"""Contract and failure-path tests for the synthetic AgentSON × MedLog demo."""
from __future__ import annotations

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from integrations.agentson_medlog.demo import (
    ContractError,
    DeliveryError,
    build_medlog_events,
    post_event,
    simulate_cgm,
    validate_session,
)


class ReceiverHandler(BaseHTTPRequestHandler):
    received = []

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length))
        self.__class__.received.append((self.path, self.headers.get("X-API-Key"), payload))
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"event_id": payload["event_id"]}).encode())

    def log_message(self, *_args):
        pass


class UnauthorizedHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.send_response(401)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"code":"unauthorized","message":"invalid key"}')

    def log_message(self, *_args):
        pass


class IntegrationContractTests(unittest.TestCase):
    def test_synthetic_session_is_agentson_v12_observation_stream(self):
        session = simulate_cgm(count=8, seed=12)
        observations = validate_session(session)
        self.assertEqual(session["version"], "1.2")
        self.assertEqual(len(observations), 8)
        self.assertTrue(all(item["data"]["synthetic"] is True for item in observations))
        self.assertTrue(all(item["data"]["unit"] == "mmol/L" for item in observations))
        self.assertTrue(all(item["type"] == "observation" for item in observations))

    def test_invalid_or_non_synthetic_data_fails_closed(self):
        session = simulate_cgm()
        session["entries"][0]["data"]["value"] = float("nan")
        with self.assertRaises(ContractError):
            validate_session(session)

        session = simulate_cgm()
        session["entries"][0]["data"]["synthetic"] = False
        with self.assertRaises(ContractError):
            validate_session(session)

    def test_invalid_unit_and_out_of_order_samples_fail_closed(self):
        session = simulate_cgm()
        session["entries"][0]["data"]["unit"] = "mg/dL"
        with self.assertRaises(ContractError):
            validate_session(session)

        session = simulate_cgm()
        session["entries"][1]["timestamp"] = session["entries"][0]["timestamp"]
        with self.assertRaises(ContractError):
            validate_session(session)

    def test_mapping_emits_only_semantically_valid_three_event_chain(self):
        bundle = build_medlog_events(simulate_cgm(count=10))
        events = bundle["events"]
        self.assertEqual([e["name"] for e in events],
                         ["inference-start", "internal-artifact", "human-output"])
        root = events[0]["payload"]["event_id"]
        self.assertIsNone(events[0]["payload"]["parent_event_id"])
        self.assertEqual(events[1]["payload"]["parent_event_id"], root)
        self.assertEqual(events[2]["payload"]["parent_event_id"], root)
        self.assertEqual(len({e["payload"]["event_id"] for e in events}), 3)
        self.assertEqual(len({e["payload"]["run_id"] for e in events}), 1)
        self.assertEqual(bundle["not_emitted"], ["outcome", "user-feedback"])
        self.assertNotIn("thought", json.dumps(bundle).lower())
        self.assertEqual(events[0]["payload"]["target_identity"]["target_id"],
                         "synthetic-subject-001")

    def test_sensor_observation_does_not_become_medlog_inference(self):
        session = simulate_cgm()
        self.assertTrue(all(e["type"] == "observation" for e in session["entries"]))
        bundle = build_medlog_events(session)
        self.assertEqual(len(bundle["events"]), 3)
        self.assertEqual(bundle["observation_count"], len(session["entries"]))

    def test_fake_receiver_accepts_expected_api_contract(self):
        ReceiverHandler.received = []
        server = HTTPServer(("127.0.0.1", 0), ReceiverHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            bundle = build_medlog_events(simulate_cgm())
            states = [post_event(f"http://127.0.0.1:{server.server_port}", "test-secret", event)
                      for event in bundle["events"]]
            self.assertEqual(states, ["accepted_unverified"] * 3)
            self.assertEqual([x[0] for x in ReceiverHandler.received], [
                "/event/inference-start", "/event/internal-artifact", "/event/human-output"
            ])
            self.assertTrue(all(x[1] == "test-secret" for x in ReceiverHandler.received))
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

    def test_receiver_auth_failure_is_not_reported_as_success(self):
        server = HTTPServer(("127.0.0.1", 0), UnauthorizedHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            event = build_medlog_events(simulate_cgm())["events"][0]
            with self.assertRaisesRegex(DeliveryError, "HTTP 401"):
                post_event(f"http://127.0.0.1:{server.server_port}", "wrong-key", event)
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

    def test_invalid_count_rejected(self):
        with self.assertRaises(ContractError):
            simulate_cgm(count=2)


if __name__ == "__main__":
    unittest.main()
