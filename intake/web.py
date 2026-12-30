"""Same-origin web client and JSON API. Tokens never travel in query strings."""
from http import HTTPStatus
import json
import logging
from pathlib import Path
import re
from urllib.parse import parse_qs

import contribute
import rule_drafts
from . import ROOT, opinions, gantz, layers, rolling
from .service import Error, require
from .visitors import Visitors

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
OPINION_FILES = {
    "/legal/overlay": (STATIC / "overlay.html", "text/html; charset=utf-8"),
    "/shared.js": (STATIC / "shared.js", "text/javascript; charset=utf-8"),
    "/overlay.js": (STATIC / "overlay.js", "text/javascript; charset=utf-8"),
    "/legal/series": (STATIC / "series.html", "text/html; charset=utf-8"),
    "/series.js": (STATIC / "series.js", "text/javascript; charset=utf-8"),
    "/legal/connect": (STATIC / "connect.html", "text/html; charset=utf-8"),
    "/connect.js": (STATIC / "connect.js", "text/javascript; charset=utf-8"),
    "/legal": (STATIC / "legal.html", "text/html; charset=utf-8"),
    "/legal/review": (STATIC / "legal.html", "text/html; charset=utf-8"),
    "/legaleffects.js": (STATIC / "legaleffects.js", "text/javascript; charset=utf-8"),
    "/gantzai.js": (STATIC / "gantzai.js", "text/javascript; charset=utf-8"),
    "/discovery.js": (STATIC / "discovery.js", "text/javascript; charset=utf-8"),
    "/precedents.js": (STATIC / "precedents.js", "text/javascript; charset=utf-8"),
    "/rolling.js": (STATIC / "rolling.js", "text/javascript; charset=utf-8"),
    "/ruling.js": (STATIC / "ruling.js", "text/javascript; charset=utf-8"),
    "/provisions.js": (STATIC / "provisions.js", "text/javascript; charset=utf-8"),
    "/layers.js": (STATIC / "layers.js", "text/javascript; charset=utf-8"),
    "/legal.js": (STATIC / "legal.js", "text/javascript; charset=utf-8"),
    "/legal.css": (STATIC / "legal.css", "text/css; charset=utf-8"),
}
LIMIT = 400 * 1024
PAGES = "https://matanpaul.github.io"


def pages_access(env, headers, path, method):
    """Allow only the public lawyer client. Only the connection exchange accepts a cross-site cookie."""
    public = ("/mode", "/legal/context", "/legal/sections")
    shared = ("/opinions", "/opinions/overlay", "/opinions/overlay/shared")
    allowed = ("GET",) if path in public else ("GET", "POST") if path in shared else ("POST",)
    connection = path == "/legal/connection"
    require(connection or path in public + shared or path == "/opinions/from-link" or
            re.fullmatch(r"/opinions/[0-9a-f]{32}(?:/(?:withdraw|respond|relations))?", path),
            "Use the service origin.", 403)
    require(not env.get("HTTP_AUTHORIZATION") and (connection or not env.get("HTTP_COOKIE")),
            "Use private access.", 403)
    if connection:
        require(env["wsgi.url_scheme"] == "https", "Use HTTPS.", 403)
        headers.extend([("Access-Control-Allow-Credentials", "true"),
                        ("Access-Control-Expose-Headers", "X-Legal-Access, X-Legal-Seconds")])
    headers.extend([("Access-Control-Allow-Origin", PAGES), ("Vary", "Origin")])
    if method == "OPTIONS":
        requested = env.get("HTTP_ACCESS_CONTROL_REQUEST_HEADERS", "").lower().split(",")
        require(env.get("HTTP_ACCESS_CONTROL_REQUEST_METHOD") in allowed and
                all(h.strip() in ("content-type", "x-legal-access") for h in requested),
                "Unsupported request.", 403)
        headers.extend([("Access-Control-Allow-Headers", "Content-Type, X-Legal-Access"),
                        ("Access-Control-Allow-Methods", ", ".join(allowed)),
                        ("Access-Control-Max-Age", "600")])
    else:
        require(method in allowed, "Unsupported method.", 405)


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
    def __init__(self, service, preview_key=None, *, public=False, railway=False, legal=False):
        self.legal = legal and not service.standalone
        if self.legal:
            opinions.setup(service)
            service.sections = layers.catalog(service)
            # Verify maintained code once, outside the request path. Ordinary
            # feedback stays available if the optional model cannot be checked.
            service.gantz = None
            try:
                service.gantz = gantz.verify(service)
            except Exception as exc:
                logging.warning("Gantz candidate unavailable (%s)", type(exc).__name__)
        self.service = service
        self.preview_key = preview_key
        if preview_key and not service.backend.demo:
            raise ValueError("Preview access cannot publish")
        if public and (preview_key or service.backend.demo):
            raise ValueError("Public sessions cannot share a preview account")
        self.visitors = Visitors(service, railway=railway) if public else None

    def route(self, env, headers):
        service = self.service
        path, method = env["PATH_INFO"], env["REQUEST_METHOD"]
        visitors = self.visitors
        origin = env.get("HTTP_ORIGIN", "")
        pages = bool(visitors and visitors.railway and self.legal and origin == PAGES and path != "/reply-count")
        if pages:
            pages_access(env, headers, path, method)
            if method == "OPTIONS":
                return 200, {}
        if path == "/legal/connection":
            require(pages, "Use the project site.", 403)
            visitors.legal_connection(env, headers, body(env))
            return 200, {}
        if path == "/mode" and method == "GET":
            mode = {"standalone": True} if service.standalone else {}
            if self.legal:
                mode["legal"] = True
                if getattr(service, "discovery_index", None) and not visitors and service.backend.demo:
                    mode["discovery"] = service.discovery_index.is_file()
                    mode["series"] = bool(getattr(service, "series", None))
                if hasattr(service,"hosted_series"):
                    mode["courtPilot"] = True
                if getattr(service, "section_ai", False):
                    mode["sectionAI"] = True
                if getattr(service, "ruling_ai", False):
                    mode["rulingAI"] = True
                if getattr(service, "gantz_ai", False):
                    mode["gantzAI"] = True
            if visitors:
                return 200, dict(mode, preview=False, public=True, session=bool(visitors.account(env)))
            return 200, dict(mode, preview=service.backend.demo)
        if visitors and visitors.railway and path == "/reply-count" and method == "GET":
            require(origin == PAGES and not env.get("HTTP_AUTHORIZATION"), "Use the project site.", 403)
            headers.extend([("Access-Control-Allow-Origin", PAGES),
                            ("Access-Control-Allow-Credentials", "true"), ("Vary", "Origin")])
            return 200, {"count": visitors.badge_count(env)}
        require(pages or not origin or origin == env["wsgi.url_scheme"] + "://" + env.get("HTTP_HOST", ""),
                "Use the service origin.", 403)
        if self.legal and path == "/legal/discovery" and method == "GET":
            from . import discovery
            index = getattr(service, "discovery_index", None)
            require(index and index.is_file() and not visitors and service.backend.demo, "Local only.", 404)
            params = parse_qs(env.get("QUERY_STRING", ""))
            key = params.get("section", [""])[0]
            info, _ = layers.read(service,key)
            cited = params.get("cites", [""])[0]
            offset = params.get("offset", ["0"])[0]
            require(len(cited) <= 100 and offset.isdecimal() and len(offset) < 7, "Invalid search.")
            return 200, discovery.browse(index,key,info["source"],cited,int(offset))
        if self.legal and path in ("/legal/context", "/legal/sections") and method == "GET":
            if visitors:
                visitors.limit(env, "browse")
            if path == "/legal/sections":
                params = parse_qs(env.get("QUERY_STRING", ""))
                if "key" in params:
                    return 200, layers.section_details(service, params["key"][0])
                return 200, layers.search(service, params.get("q", [""])[0],
                                          params.get("section", [""])[0], params.get("offset", ["0"])[0],
                                          params.get("law", [""])[0])
            return 200, dict(opinions.context(service), chain=rolling.context(service))
        auth = env.get("HTTP_AUTHORIZATION", "")
        catalog = service.standalone and re.fullmatch(
            rf"/(rules|baseline|sources)(?:/({contribute.KEY}))?", path)
        finding = re.fullmatch(r"/findings/([0-9a-f]{64})", path)
        read = re.fullmatch(r"/submissions/([0-9a-f]{32})/read", path)
        if visitors and not auth:
            if not pages and method != "GET":
                require(origin and env["wsgi.url_scheme"] == "https"
                        and env.get("HTTP_SEC_FETCH_SITE", "same-origin") == "same-origin",
                        "Use the service origin.", 403)
            if self.legal and visitors.railway and path == "/legal/access" and method == "POST":
                data = body(env)
                require(set(data) <= {"remember"} and isinstance(data.get("remember", False), bool),
                        "Choose a connection type.")
                visitors.legal_grant(env, headers, remember=data.get("remember", False))
                return 200, {}
            if path == "/session" and method in {"POST", "DELETE"}:
                require(not body(env), "Send an empty object.")
                visitors.session(env, headers, end=method == "DELETE")
                return 200, {"session": method == "POST"}
            if (path == "/tasks" or finding or catalog) and method == "GET":
                visitors.limit(env, "browse")
            else:
                grant = env.get("HTTP_X_LEGAL_ACCESS", "")
                if pages:
                    account = visitors.legal_account(grant) if grant else None
                else:
                    account = visitors.account(env)
                if (not account and method=="GET" and self.legal and hasattr(service,"hosted_series")
                        and path in ("/opinions/overlay","/opinions/overlay/shared")):
                    account = (-1,"")
                require(account, "Please enable cookies and reopen the workspace.", 401)
                if self.legal and path.startswith("/opinions"):
                    visitors.limit(env, "browse" if method == "GET" else "submit")
                if not read and method in {"POST", "PATCH"} and (path in {"/claim", "/submit", "/findings"}
                                                    or path.startswith("/submissions/")):
                    visitors.limit(env, "claim" if path in {"/claim", "/findings"} else "submit")
        else:
            token = auth[7:] if auth.startswith("Bearer ") else ""
            account = service.auth(self.preview_key or token)
        if self.legal and path.startswith("/opinions"):
            if path in ("/opinions/overlay","/opinions/overlay/shared","/opinions/overlay/panel"):
                require(((not visitors and service.backend.demo) or (visitors and hasattr(service,"hosted_series"))) and getattr(service,"auto_review",False),
                        "Local only.",404)
                require(method in ("GET","POST"),"Unsupported method.",405)
                if visitors and path.endswith("/panel"):
                    require(auth,"Reviewer key required.",403)
                from . import auto_review
                params = parse_qs(env.get("QUERY_STRING",""))
                if path != "/opinions/overlay":
                    from . import shared_overlay
                    return 200, shared_overlay.route(service,account[0],params.get("section",[""])[0],
                                                    params.get("cites",[""])[0],body(env) if method=="POST" else None,
                                                    staff=path.endswith("/panel"))
                return 200, auto_review.route(service,account[0],params.get("section",[""])[0],
                                              params.get("cites",[""])[0],body(env) if method=="POST" else None)
            if path in ("/opinions/series", "/opinions/series/inbox"):
                require(not visitors and service.backend.demo and getattr(service, "series", None),
                        "Local only.", 404)
                require(method in ("GET", "POST"), "Unsupported method.", 405)
                from . import series
                return 200, series.route(service, account[0], body(env) if method == "POST" else None,
                                         path.endswith("/inbox"))
            if path in {"/opinions", "/opinions/inbox"} and method == "GET":
                params = parse_qs(env.get("QUERY_STRING", ""))
                cursor = params.get("before", [""])[0]
                section = params.get("section", [""])[0]
                return 200, opinions.listing(service, account[0], path.endswith("inbox"), cursor, section)
            if path == "/opinions/from-link" and method == "POST":
                from . import judgment_url
                # Complete the bounded download before opening the database transaction.
                form, source = judgment_url.prepare(service, body(env))
                return 201, opinions.write(service, account[0], form, imported=source)
            if path == "/opinions" and method == "POST":
                return 201, opinions.write(service, account[0], body(env))
            target = re.fullmatch(r"/opinions/([0-9a-f]{32})(?:/(withdraw|triage|propose|respond|verify|relations))?", path)
            if target and method == "POST":
                return 200, opinions.write(service, account[0], body(env), target[1], target[2])
        if service.standalone:
            after = parse_qs(env.get("QUERY_STRING", "")).get("after", [""])[0]
            if method == "GET" and catalog:
                return 200, service.catalog(catalog[1], catalog[2], after)
            if method == "GET" and path == "/reviews":
                return 200, service.inbox(account, after)
            review = re.fullmatch(r"/reviews/([a-f0-9]{32})", path)
            if review and method in {"GET", "POST"}:
                return 200, service.review(account, review[1], body(env) if method == "POST" else None)
            revision = re.fullmatch(r"/submissions/([a-f0-9]{32})/revisions/([1-9][0-9]?)", path)
            if revision and method == "GET":
                return 200, service.revision(account, revision[1], int(revision[2]))
        if finding and method == "GET":
            return 200, service.finding(finding[1])
        if path == "/findings" and method == "POST":
            return 202, service.report(account, body(env))
        if path == "/tasks" and method == "GET":
            params = parse_qs(env.get("QUERY_STRING", ""), keep_blank_values=True)
            value = params.get("size", [str(contribute.DEFAULT_SIZE)])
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
            if visitors and visitors.railway and not auth and env.get("HTTP_SEC_FETCH_SITE") == "same-origin":
                visitors.enable_badge(env, headers)
            return 200, service.listing(account)
        if read and method == "POST":
            return 200, service.mark_read(account, read[1], body(env))
        match = re.fullmatch(r"/submissions/([0-9a-f]{32})", path)
        if match:
            if method == "GET":
                return 200, service.status(account, match[1])
            if method == "PATCH":
                return 202, service.submit(account, match[1], body(env), patch=True)
        raise Error(404, "No such endpoint.")

    def __call__(self, env, start_response):
        path = env["PATH_INFO"]
        headers = []
        mime = "application/json; charset=utf-8"
        files = OPINION_FILES if self.legal and path in OPINION_FILES else FILES
        if not self.service.standalone and path in files and env["REQUEST_METHOD"] == "GET":
            file, mime = files[path]
            code, payload = 200, file.read_bytes()
        else:
            try:
                code, data = self.route(env, headers)
            except Error as exc:
                code, data = exc.status, {"error": str(exc)}
            except Exception as exc:
                logging.warning("Request failed (%s)", type(exc).__name__)
                code, data = 503, {"error": "Temporarily unavailable. Try again shortly."}
            payload = json.dumps(data, ensure_ascii=False).encode()
        headers += [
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
