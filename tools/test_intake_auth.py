"""No GitHub network access or private keys are required by CI."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from intake.auth import AppToken, credentials
from intake.github import GitHub
from intake.service import Error, Preview, Service, token_hash


class TestIntakeAuth(unittest.TestCase):
    def setUp(self):
        self.repo = "owner/law"
        self.login = "volunteer[bot]"
        self.app = AppToken(self.repo, self.login, 11, 12, b"test only")
        self.github = GitHub(self.repo, self.login, self.app)
        self.issued = 0
        self.now = 100000
        self.install = dict(id=12, app_id=11, app_slug="volunteer", account={"login": "owner"})

        def request(path, signed, method="GET", body=None):
            self.assertEqual(signed, "signed")
            if method == "GET":
                self.assertEqual(path, "repos/owner/law/installation")
                return self.install
            self.assertEqual((method, path), ("POST", "app/installations/12/access_tokens"))
            self.assertEqual(body, {"repositories": ["law"], "permissions": {
                "contents": "write", "issues": "write", "pull_requests": "write"}})
            self.issued += 1
            expires = datetime.fromtimestamp(self.now + 3600, timezone.utc)
            return dict(expires_at=expires.isoformat().replace("+00:00", "Z"), token=f"issued-{self.issued}")

        for p in (patch("intake.auth.sign", return_value="signed"),
                  patch("intake.auth.request_json", side_effect=request),
                  patch("intake.auth.time.time", side_effect=lambda: self.now)):
            p.start()
            self.addCleanup(p.stop)

    def test_refresh_before_expiry_and_coalesce_concurrent_requests(self):
        token = self.app.get()
        self.now += 3299
        self.assertEqual(self.app.get(), token)
        self.now += 1
        with ThreadPoolExecutor(max_workers=8) as threads:
            tokens = set(threads.map(lambda _: self.app.get(), range(24)))
        self.assertEqual(tokens, {"issued-2"})
        self.assertEqual(self.app.get(rejected=token), "issued-2")
        self.assertEqual(self.issued, 2)

    @patch("intake.github.request_json")
    def test_retry_revoked_token_only_once(self, request):
        denied = HTTPError("https://api.github.com", 401, "Unauthorized", {}, None)
        request.side_effect = [denied, {"id": 5}]
        self.assertEqual(self.github.api("issues", "POST", {"title": "test"}), {"id": 5})
        self.assertEqual([call.args[1] for call in request.call_args_list], ["issued-1", "issued-2"])
        request.side_effect = denied
        with self.assertRaises(HTTPError):
            self.github.api("commits/main")
        self.assertEqual(request.call_count, 4)
        request.side_effect = HTTPError("https://api.github.com", 403, "Forbidden", {}, None)
        with self.assertRaises(HTTPError):
            self.github.api("issues", "POST", {"title": "test"})
        self.assertEqual(request.call_count, 5)

    def test_do_not_mint_for_the_wrong_installation(self):
        self.install["app_slug"] = "different"
        with self.assertRaises(RuntimeError):
            self.app.get()
        self.assertEqual(self.issued, 0)

    def test_environment_modes_are_exclusive(self):
        with patch.dict(os.environ, {"INTAKE_APP_ID": "11", "INTAKE_INSTALLATION_ID": "12",
                                    "INTAKE_APP_PRIVATE_KEY": "dummy"}, clear=True):
            self.assertIsInstance(credentials(self.repo, self.login), AppToken)
            self.assertNotIn("INTAKE_APP_PRIVATE_KEY", os.environ)
            os.environ["INTAKE_TOKEN_FILE"] = "unused"
            with self.assertRaises(ValueError):
                credentials(self.repo, self.login)
        with patch.dict(os.environ, {"INTAKE_TOKEN_FILE": "/token"}, clear=True):
            self.assertEqual(credentials(self.repo, self.login), Path("/token"))

    def test_bind_database_to_repository_and_never_restore_revoked_access(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "test.sqlite"
            service = Service(db, Preview(), queue={})
            service.bind(self.repo, token_hash("first"))
            account, _ = service.auth("first")
            service.rotate(account, revoke=True)
            again = Service(db, Preview(), queue={})
            again.bind(self.repo, token_hash("first"))
            with self.assertRaises(Error):
                again.auth("first")
            with self.assertRaises(ValueError):
                again.bind("owner/staging")
