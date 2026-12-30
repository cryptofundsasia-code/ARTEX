import fcntl
import json
import tempfile
import unittest
from unittest.mock import patch

import audit


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.file = tempfile.NamedTemporaryFile()
        self.addCleanup(self.file.close)
        self.fd = self.file.fileno()

    def events(self):
        self.file.seek(0)
        lines = self.file.read()
        self.assertNotIn(b"fake-secret", lines)
        return [json.loads(line)["state"] for line in lines.splitlines()]

    @patch("audit.catalog")
    @patch("audit.isolated_request", return_value=False)
    def test_denied(self, probe, api):
        self.assertEqual(audit.check(self.fd, True, "fake-secret"), "sandbox_failed")
        api.assert_not_called()
        self.assertEqual(self.events(), ["start", "sandbox_failed"])

    @patch("audit.catalog")
    @patch("audit.isolated_request", return_value=True)
    def test_no_network(self, probe, api):
        self.assertEqual(audit.check(self.fd, False, ""), "isolated_only")
        self.assertEqual(audit.check(self.fd, True, ""), "missing_key")
        api.assert_not_called()

    @patch("audit.isolated_request")
    def test_busy(self, probe):
        with open(self.file.name, "ab") as other:
            fcntl.flock(other, fcntl.LOCK_EX)
            self.assertEqual(audit.check(self.fd, True, "fake-secret"), "busy")
        probe.assert_not_called()
        self.assertEqual(self.events(), ["busy"])

    @patch("audit.catalog")
    @patch("audit.record", side_effect=OSError)
    def test_log_required(self, log, api):
        with self.assertRaises(OSError):
            audit.check(self.fd, True, "fake-secret")
        api.assert_not_called()

    @patch("audit.http.client.HTTPSConnection")
    @patch("audit.isolated_request", return_value=True)
    def test_fixed_route(self, probe, https):
        conn = https.return_value
        response = conn.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"data":[{"id":"fixture"}]}'
        self.assertEqual(audit.check(self.fd, True, "fake-secret"), "available")
        self.assertEqual(https.call_args.args, ("api.deepseek.com", 443))
        conn.request.assert_called_once_with("GET", "/models", headers={"Authorization": "Bearer fake-secret"})
        self.assertEqual(self.events(), ["start", "connecting", "available"])

    @patch("audit.http.client.HTTPSConnection")
    def test_bad_responses(self, https):
        response = https.return_value.getresponse.return_value
        for status, body, expected in [(302, b"", "http_302"), (401, b"", "http_401"),
                                      (200, b"{}", "invalid"), (200, b"x"*65537, "oversize")]:
            response.status, response.read.return_value = status, body
            self.assertEqual(audit.catalog("fake-secret"), expected)
        self.assertEqual(https.return_value.request.call_count, 4)

    @patch("audit.subprocess.run")
    def test_namespace(self, run):
        run.return_value.returncode = 0
        run.return_value.stdout = b"catalog-v1\nextra"
        self.assertFalse(audit.isolated_request())
        self.assertIn("--unshare-all", run.call_args.args[0])
        self.assertEqual(run.call_args.kwargs["env"], {})
