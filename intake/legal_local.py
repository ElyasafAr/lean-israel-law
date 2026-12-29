"""Loopback-only opinion service. No GitHub backend or shared preview identity."""
from http.cookies import SimpleCookie
from pathlib import Path
from wsgiref.simple_server import make_server, WSGIRequestHandler
import argparse
import logging
import os

from . import opinions, layers, local_ai, discovery
from .service import Preview, Service
from .web import Application, OPINION_FILES

class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8796)
    parser.add_argument("--dir", type=Path, default=Path(".intake-state/legal"))
    args = parser.parse_args()
    args.dir.mkdir(exist_ok=True, parents=True)
    service = Service(args.dir / "opinions.sqlite", Preview())
    service.bind("local-legal")
    service.discovery_index = discovery.DEFAULT
    key = args.dir / "reviewer.key"
    if not key.exists():
        with key.open("x") as stream:
            stream.write(opinions.invite(service)[1])
    app = Application(service, legal=True)
    service.scope_ai = service.ruling_ai = service.gantz_ai = local_ai.available()
    if service.discovery_index.is_file():
        from . import series, auto_review
        auto_review.start(service)
        try:
            service.series = series.prepare(service)
        except Exception as exc:
            logging.warning("Case series unavailable (%s)", type(exc).__name__)
    layers.start(service)
    host = f"127.0.0.1:{args.port}"
    allowed = {*OPINION_FILES, "/mark.svg", "/dm-sans.woff2", "/rubik.woff2",
               "/mode", "/legal/discovery", "/legal/sections", "/legal/context", "/opinions"}
    def local(env, start):
        path = env["PATH_INFO"]
        if (env.get("HTTP_HOST") != host or (path not in allowed and not path.startswith("/opinions/"))
                or (env["REQUEST_METHOD"] != "GET" and env.get("HTTP_ORIGIN") != "http://" + host)
                or env.get("HTTP_SEC_FETCH_SITE") == "cross-site" and path.startswith("/opinions")):
            start("403 Forbidden", [])
            return [b""]
        cookie = None
        if path.startswith("/opinions") and not env.get("HTTP_AUTHORIZATION"):
            jar = SimpleCookie(env.get("HTTP_COOKIE", ""))
            name = "local_opinion_" + str(args.port)
            if name in jar:
                token = jar[name].value
            else:
                _, token = service.invite()
                cookie = f"{name}={token}; Path=/opinions; HttpOnly; SameSite=Strict"
            env["HTTP_AUTHORIZATION"] = "Bearer " + token
        def respond(status, headers):
            if cookie:
                headers.append(("Set-Cookie", cookie))
            return start(status, headers)
        return app(env, respond)
    with make_server("127.0.0.1", args.port, local, handler_class=Quiet) as server:
        print(f"http://{host}/legal", flush=True)
        server.serve_forever()

if __name__ == "__main__":
    main()
