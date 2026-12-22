"""Run with python -m intake from the repository root."""
import argparse
import fcntl
import logging
import os
from pathlib import Path
import tempfile
import threading
import time

from .auth import credentials
from .github import GitHub
from .service import Preview, Service
from .web import Application, LIMIT


def run(service, args, preview_key=None):
    from waitress import serve

    def worker():
        while True:
            try:
                if not service.work():
                    time.sleep(0.5)
            except Exception as exc:
                logging.warning("Queue unavailable (%s)", type(exc).__name__)
                time.sleep(5)

    with open(str(service.path) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        host = "127.0.0.1" if preview_key else args.host
        public = not preview_key and os.environ.get("INTAKE_PUBLIC") == "1"
        if public and not args.https:
            raise ValueError("Public participation requires HTTPS")
        application = Application(service, preview_key, public=public,
                                  railway=bool(os.environ.get("RAILWAY_ENVIRONMENT_ID")))
        threading.Thread(target=worker, name="intake", daemon=True).start()
        print(f"Volunteer intake at http://{host}:{args.port}", flush=True)
        serve(application, host=host, port=args.port,
              max_request_body_size=LIMIT, url_scheme="https" if args.https else "http",
              threads=6, expose_tracebacks=False)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=os.environ.get("INTAKE_DB"))
    actions = parser.add_subparsers(dest="command", required=True)
    actions.add_parser("invite").add_argument("--credit", default="")
    for command in ("revoke", "rotate"):
        actions.add_parser(command).add_argument("account", type=int)
    for command in ("serve", "preview"):
        serve = actions.add_parser(command)
        serve.add_argument("--port", type=int, default=os.environ.get("PORT", "8787") if command == "serve" else 8787)
        if command == "serve":
            serve.add_argument("--host", default="127.0.0.1")
        serve.add_argument("--https", action="store_true", help="Behind a same-origin TLS proxy")
    args = parser.parse_args()
    if args.command == "preview":
        with tempfile.TemporaryDirectory() as temp:
            service = Service(Path(temp) / "preview.sqlite", Preview())
            run(service, args, service.invite()[1])
        return
    if not args.db:
        parser.error("Set INTAKE_DB or pass --db before the command")
    if args.command == "serve":
        required = ["INTAKE_REPO", "INTAKE_BOT"]
        if not all(os.environ.get(k) for k in required):
            parser.error("Set " + ", ".join(required))
        repo, bot = (os.environ[k] for k in required)
        backend = GitHub(repo, bot, credentials(repo, bot))
        backend.snapshot()  # Fail closed on broken access or stale sources.
        service = Service(args.db, backend)
        service.bind(repo, os.environ.get("INTAKE_FIRST_KEY_SHA256"))
        run(service, args)
    else:
        service = Service(args.db, Preview(), queue={})
        if args.command == "invite":
            account, key = service.invite(args.credit)
        else:
            account = args.account
            key = service.rotate(account, revoke=args.command == "revoke")
        print(f"Account {account}")
        if key:
            print(key)


if __name__ == "__main__":
    main()
