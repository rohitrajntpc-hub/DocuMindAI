import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import blackbox


class NegativeDocumentTests(unittest.TestCase):
    def assess(self, expected, upload_code, extraction=None):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            content = b"synthetic rejection test"
            (root / "sample.pdf").write_bytes(content)
            doc = {
                "id": "sample",
                "file": "sample.pdf",
                "sha256": hashlib.sha256(content).hexdigest(),
                "expected": expected,
            }
            roles = {role: Mock() for role in ("accountant", "viewer", "foreign")}
            roles["accountant"].request.side_effect = [extraction, {}]
            upload = {"id": "test-document"} if upload_code == 201 else None
            with (
                patch.object(blackbox, "ROOT", root),
                patch.object(blackbox, "response", side_effect=[(upload_code, upload)] + [(403, None)] * 6),
            ):
                result = blackbox.process(doc, roles, "/test-workspace", root, "run-")
            self.assertTrue(result["terminal"])
            return result["errors"]

    def test_corrupt_and_locked_documents_can_be_rejected_during_processing(self):
        for outcome in ("invalid_pdf", "encrypted_pdf"):
            with self.subTest(outcome=outcome):
                self.assertEqual(self.assess("pipeline_reject", 201, {
                    "status": "failed", "outcome": outcome,
                }), [])

    def test_worker_outage_is_not_a_successful_rejection(self):
        self.assertTrue(self.assess("pipeline_reject", 201, {
            "status": "failed", "outcome": "ocr_timeout",
        }))

    def test_upload_should_not_queue_an_unsupported_file(self):
        self.assertTrue(self.assess("reject", 201, {
            "status": "failed", "outcome": "invalid_pdf",
        }))

    def test_rate_limit_is_not_a_successful_rejection(self):
        self.assertTrue(self.assess("reject", 429))

    def test_upload_content_rejection_still_passes(self):
        self.assertEqual(self.assess("reject", 415), [])
