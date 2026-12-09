"""Exercise the actual upstream FastAPI receiver with synthetic adapter payloads.

The receiver's OTLP side effects are mocked; this test verifies its real
OpenAPI validation, authentication, endpoint routing and event-ID de-duplication.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from integrations.agentson_medlog.demo import build_medlog_events, simulate_cgm

ROOT = Path(__file__).resolve().parents[1]
RECEIVER_DIR = ROOT / "system" / "event-receiver"


@unittest.skipUnless((RECEIVER_DIR / "app.py").is_file(),
                     "initialise the MedLog-system submodule to run reference receiver tests")
class ReferenceReceiverIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(RECEIVER_DIR))
        cls.db = tempfile.NamedTemporaryFile(delete=False)
        cls.db.close()
        os.environ["MEDLOG_API_KEY"] = "agentson-medlog-integration-test"
        os.environ["EVENT_ID_DB_PATH"] = cls.db.name
        os.environ.setdefault("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:4318")
        import app as receiver  # pylint: disable=import-outside-toplevel
        from fastapi.testclient import TestClient  # pylint: disable=import-outside-toplevel

        cls.receiver = receiver
        cls.client_type = TestClient
        cls.emit_patch = patch.object(receiver, "_emit")
        cls.trace_patch = patch.object(receiver, "_emit_trace")
        cls.emit_patch.start()
        cls.trace_patch.start()

    @classmethod
    def tearDownClass(cls):
        cls.emit_patch.stop()
        cls.trace_patch.stop()
        cls.receiver.app.state.db_conn.close()
        Path(cls.db.name).unlink(missing_ok=True)
        Path(f"{cls.db.name}-wal").unlink(missing_ok=True)
        Path(f"{cls.db.name}-shm").unlink(missing_ok=True)
        sys.path.remove(str(RECEIVER_DIR))

    def test_adapter_payloads_pass_real_medlog_openapi_receiver(self):
        client = self.client_type(self.receiver.app)
        bundle = build_medlog_events(simulate_cgm(count=9, seed=44))
        headers = {"X-API-Key": os.environ["MEDLOG_API_KEY"]}
        for event in bundle["events"]:
            response = client.post(event["path"], json=event["payload"], headers=headers)
            self.assertEqual(response.status_code, 201, response.text)
            self.assertEqual(response.json()["event_id"], event["payload"]["event_id"])

        duplicate = client.post(
            bundle["events"][0]["path"],
            json=bundle["events"][0]["payload"],
            headers=headers,
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(duplicate.json()["code"], "duplicate_event")

    def test_receiver_rejects_missing_api_key(self):
        client = self.client_type(self.receiver.app)
        response = client.post("/event/outcome", json={})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "unauthorized")


if __name__ == "__main__":
    unittest.main()
