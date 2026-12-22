"""Same-origin web client and JSON API. Tokens never travel in query strings."""
from http import HTTPStatus
import json
import logging
from pathlib import Path
import re
from urllib.parse import parse_qs

import rule_drafts
from . import ROOT
from .service import Error, require

STATIC = Path(__file__).with_name("static")
FILES = {
    "/": (STATIC / "index.html", "text/html; charset=utf-8"),
    "/intake.js": (STATIC / "intake.js", "text/javascript; charset=utf-8"),
    "/intake.css": (STATIC / "intake.css", "text/css; charset=utf-8"),
    "/mark.svg": (ROOT / "site-src/mark.svg", "image/svg+xml"),
    "/reading.webp": (ROOT / "site-src/reading.webp", "image/webp"),
    "/rubik.woff2": (ROOT / "site-src/fonts/rubik.woff2", "font/woff2"),
    "/dm-sans.woff2": (ROOT / "site-src/fonts/dm-sans.woff2", "font/woff2"),
}
LIMIT = 400 * 1024


def body(env):
    require(env.get("CONTENT_TYPE", "").split(";")[0].strip() == "application/json",
            "Send a JSON object.", 415)
    length = env.get("CONTENT_LENGTH", "")
    require(length.isdecimal(), "A content length is required.", 411)
    require(len(length) < 9 and int(length) <= LIMIT, "Request exceeds 400 KiB.", 413)
    try:
        data = json.loads(env["wsgi.input"].read(int(length)).decode(),
                          object_pairs_hook=rule_drafts.unique_fields)
        # Reject non-finite numbers and isolated surrogates before persistence.
        json.dumps(data, allow_nan=False, ensure_ascii=False).encode()
    except (ValueError, OverflowError, RecursionError) as exc:
        raise Error(400, "Invalid JSON. Check duplicate fields, numbers and encoding.") from exc
    require(isinstance(data, dict), "Send a JSON object.")
    return data


class Application:
    def __init__(self, service, preview_key=None):
        self.service = service
        self.preview_key = preview_key
        if preview_key and not service.backend.demo:
            raise ValueError("Preview access cannot publish")

    def route(self, env):
        service = self.service
        path, method = env["PATH_INFO"], env["REQUEST_METHOD"]
        if path == "/mode" and method == "GET":
            return 200, {"preview": service.backend.demo}
        require(not env.get("HTTP_ORIGIN") or env["HTTP_ORIGIN"] ==
                env["wsgi.url_scheme"] + "://" + env.get("HTTP_HOST", ""), "Use the service origin.", 403)
        auth = env.get("HTTP_AUTHORIZATION", "")
        token = auth[7:] if auth.startswith("Bearer ") else ""
        account = service.auth(self.preview_key or token)
        if path == "/tasks" and method == "GET":
            params = parse_qs(env.get("QUERY_STRING", ""), keep_blank_values=True)
            value = params.get("size", ["1"])
            require(len(value) == 1 and value[0] in ("1", "5", "10"), "Choose size 1, 5 or 10.")
            return 200, service.tasks(int(value[0]))
        if path == "/claim" and method == "POST":
            return 202, service.claim(account, body(env))
        if path == "/submit" and method == "POST":
            data = body(env)
            identifier = data.pop("id", None)
            require(isinstance(identifier, str), "Include the assignment id.")
            return 202, service.submit(account, identifier, data)
        if path == "/submissions" and method == "GET":
            return 200, service.listing(account)
        match = re.fullmatch(r"/submissions/([0-9a-f]{32})", path)
        if match:
            if method == "GET":
                return 200, service.status(account, match[1])
            if method == "PATCH":
                return 202, service.submit(account, match[1], body(env), patch=True)
        raise Error(404, "No such endpoint.")

    def __call__(self, env, start_response):
        path = env["PATH_INFO"]
        mime = "application/json; charset=utf-8"
        if path in FILES and env["REQUEST_METHOD"] == "GET":
            file, mime = FILES[path]
            code, payload = 200, file.read_bytes()
        else:
            try:
                code, data = self.route(env)
            except Error as exc:
                code, data = exc.status, {"error": str(exc)}
            except Exception as exc:
                logging.warning("Request failed (%s)", type(exc).__name__)
                code, data = 503, {"error": "Temporarily unavailable. Try again shortly."}
            payload = json.dumps(data, ensure_ascii=False).encode()
        headers = [
            ("Content-Type", mime), ("Content-Length", str(len(payload))),
            ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"),
            ("X-Content-Type-Options", "nosniff"),
            ("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'; "
             "base-uri 'none'; form-action 'none'"),
        ]
        if code == 202:
            headers.append(("Location", "/submissions/" + data["id"]))
        start_response(f"{code} {HTTPStatus(code).phrase}", headers)
        return [payload]
