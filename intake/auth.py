"""GitHub credentials for a single repository. Never write installation tokens to disk."""
from datetime import datetime
import json
import os
from pathlib import Path
import threading
import time
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request_json(path, token, method="GET", data=None):
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
               "Content-Type": "application/json", "User-Agent": "lean-israel-law-intake"}
    request = Request("https://api.github.com/" + path, method=method, headers=headers,
                      data=None if data is None else json.dumps(data).encode())
    with build_opener(NoRedirect()).open(request, timeout=20) as response:
        return json.load(response)


def sign(app_id, key, now):
    import jwt  # Optional for preview, tests and existing token-file installations.
    return jwt.encode({"iat": now - 60, "exp": now + 300, "iss": str(app_id)}, key, algorithm="RS256")


class AppToken:
    """Refresh on demand. One caller mints a replacement even under concurrent requests."""

    def __init__(self, repo, login, app_id, installation_id, key):
        self.repo, self.login = repo, login
        self.app_id = int(app_id)
        self.installation_id = int(installation_id)
        if min(self.app_id, self.installation_id) < 1 or not key.strip():
            raise ValueError("Invalid GitHub App configuration")
        self.key = key
        self.lock = threading.Lock()
        self.token = None
        self.renew_at = 0

    def get(self, rejected=None):
        with self.lock:
            now = int(time.time())
            if self.token and self.token != rejected and now < self.renew_at:
                return self.token
            self.token = None
            bearer = sign(self.app_id, self.key, now)
            # Check identity before creating a token. Never silently publish as another account.
            installation = request_json(f"repos/{self.repo}/installation", bearer)
            if (installation["id"] != self.installation_id or installation["app_id"] != self.app_id
                    or installation["app_slug"] + "[bot]" != self.login
                    or installation["account"]["login"] != self.repo.split("/")[0]
                    or installation.get("suspended_at")):
                raise RuntimeError("GitHub App does not match the configured installation")
            response = request_json(f"app/installations/{self.installation_id}/access_tokens", bearer,
                                    "POST", {"repositories": [self.repo.split("/")[1]],
                                             "permissions": {"contents": "write", "issues": "write",
                                                             "pull_requests": "write"}})
            expiry = datetime.fromisoformat(response["expires_at"].replace("Z", "+00:00"))
            if expiry.tzinfo is None or expiry.timestamp() <= now + 300 or not response.get("token"):
                raise RuntimeError("Invalid installation credential lifetime")
            self.renew_at = expiry.timestamp() - 300
            self.token = response["token"]
            return self.token


def credentials(repo, login):
    token_file = os.environ.get("INTAKE_TOKEN_FILE")
    key = os.environ.pop("INTAKE_APP_PRIVATE_KEY", "")
    key_file = os.environ.get("INTAKE_APP_KEY_FILE")
    app_id = os.environ.get("INTAKE_APP_ID")
    installation = os.environ.get("INTAKE_INSTALLATION_ID")
    if token_file and not any((key, key_file, app_id, installation)):
        return Path(token_file)
    if token_file or not app_id or not installation or bool(key) == bool(key_file):
        raise ValueError("Configure either INTAKE_TOKEN_FILE or a GitHub App with one private key source")
    return AppToken(repo, login, app_id, installation, Path(key_file).read_bytes() if key_file else key)
