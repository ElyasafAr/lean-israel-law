"""Run with python -m intake from the repository root."""
import argparse
import fcntl
import logging
import os
from pathlib import Path
import tempfile
import threading
import time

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
        threading.Thread(target=worker, name="intake", daemon=True).start()
        print(f"Volunteer intake at http://127.0.0.1:{args.port}", flush=True)
        serve(Application(service, preview_key), host="127.0.0.1", port=args.port,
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
        serve.add_argument("--port", type=int, default=8787)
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
        required = ["INTAKE_REPO", "INTAKE_BOT", "INTAKE_TOKEN_FILE"]
        if not all(os.environ.get(k) for k in required):
            parser.error("Set " + ", ".join(required))
        backend = GitHub(*(os.environ[k] for k in required))
        backend.snapshot()  # Fail closed on broken access or stale sources.
        run(Service(args.db, backend), args)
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
