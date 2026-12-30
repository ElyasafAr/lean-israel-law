"""Private browser sessions for the public workspace. Never send their tokens in JSON."""
import hashlib
import ipaddress
import json
import re
import secrets
import unicodedata

from .service import require, token_hash

COOKIE = "__Host-volunteer"
DRAFT_COOKIE = "__Host-legal-unlock"
BADGE = "__Host-volunteer-count"
LIFETIME = 90 * 86400
# Rolling windows in seconds, per network and across the service. Deleting cookies
# cannot reset the limits on creating GitHub work or running the prover.
LIMITS = {
    "browse": ((60, 60, 1200),),
    "session": ((600, 8, 100), (86400, 30, 1000)),
    "autosave": ((60, 240, 6000),),
    "unlock": ((600, 10, 150),),
    "claim": ((600, 6, 30), (3600, 15, 75), (86400, 30, 400)),
    "submit": ((600, 20, 60), (3600, 50, 150)),
}


class Visitors:
    def __init__(self, service, *, railway=False):
        self.service = service
        self.railway = railway
        with service.transaction() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS visitor_salt(id INTEGER PRIMARY KEY, salt BLOB);
                CREATE TABLE IF NOT EXISTS badge_sessions(session TEXT PRIMARY KEY, badge TEXT UNIQUE NOT NULL);
                CREATE TABLE IF NOT EXISTS legal_edits(
                    session TEXT NOT NULL, slot TEXT NOT NULL, revision INTEGER NOT NULL,
                    payload TEXT NOT NULL, updated INTEGER NOT NULL, PRIMARY KEY(session, slot));
                CREATE TABLE IF NOT EXISTS draft_locks(
                    session TEXT PRIMARY KEY, salt BLOB NOT NULL, verifier BLOB NOT NULL,
                    unlocked TEXT, revision INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS requests(kind TEXT, network BLOB, at INTEGER, until INTEGER);
                CREATE INDEX IF NOT EXISTS recent ON requests(kind, at);
                CREATE INDEX IF NOT EXISTS cleanup ON requests(until);
                CREATE INDEX IF NOT EXISTS expiry ON sessions(expires);
            """)
            # Retire only the temporary Pages credentials, including on upgrades
            # where they would otherwise survive a rollback. Preserve Railway sessions.
            for table in ("legal_grants", "legal_connections"):
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                    db.execute(f"DELETE FROM {table}")
            db.execute("INSERT OR IGNORE INTO visitor_salt VALUES(1,?)", (secrets.token_bytes(32),))
            self.salt = db.execute("SELECT salt FROM visitor_salt WHERE id=1").fetchone()[0]

    def limit(self, env, kind, *, session=None):
        # Only Railway's edge is trusted to supply X-Real-IP. Group IPv6 by /64.
        peer = env.get("HTTP_X_REAL_IP" if self.railway else "REMOTE_ADDR", "")
        try:
            ip = ipaddress.ip_address(peer)
            ip = getattr(ip, "ipv4_mapped", None) or ip
            group = ip.packed[:8]
        except ValueError:
            group = b"unknown"
        # A shared office must not share one passphrase retry budget.
        if session is not None:
            group = session.encode()
        network = hashlib.blake2b(group, key=self.salt, digest_size=16).digest()
        now = int(self.service.now())
        with self.service.transaction() as db:
            db.execute("DELETE FROM requests WHERE until<=?", (now,))
            for window, local, total in LIMITS[kind]:
                count, shared = db.execute(
                    "SELECT count(*), count(*) FILTER (WHERE network=?) FROM requests WHERE kind=? AND at>?",
                    (network, kind, now - window)).fetchone()
                require(count < total and shared < local, "Too many requests. Please try again later.", 429)
            db.execute("INSERT INTO requests VALUES(?,?,?,?)",
                       (kind, network, now, now + LIMITS[kind][-1][0]))

    @staticmethod
    def _cookie(env, name):
        values = re.findall(r"(?:^|;\s*)" + name + r"=([A-Za-z0-9_-]{43})(?=;|$)",
                            env.get("HTTP_COOKIE", ""))
        return token_hash(values[0]) if len(values) == 1 else None

    def account(self, env, *, drafts=False):
        digest = self._cookie(env, COOKIE)
        if not digest:
            return None
        with self.service.transaction() as db:
            account = db.execute("SELECT owner, '' FROM sessions WHERE digest=? AND expires>?",
                                 (digest, int(self.service.now()))).fetchone()
            if account and drafts:
                require(self._lock_state(db, env, digest) != "locked", "Unlock your drafts first.", 423)
            return account

    def _lock_state(self, db, env, session):
        row = db.execute("SELECT unlocked FROM draft_locks WHERE session=?", (session,)).fetchone()
        if not row:
            return "off"
        return "open" if row[0] and row[0] == self._cookie(env, DRAFT_COOKIE) else "locked"

    def draft_state(self, env):
        with self.service.transaction() as db:
            return self._lock_state(db, env, self._cookie(env, COOKIE))

    def autosave(self, env, data):
        """Unsubmitted editor state. It never enters the opinions or review tables."""
        session = self._cookie(env, COOKIE)
        require(session, "Open your workspace first.", 401)
        listing = set(data) == {"list"} and data["list"] is True
        slot = data.get("slot")
        require(listing or isinstance(slot, str) and re.fullmatch(r"[a-f0-9]{32}", slot), "Invalid editor.")
        reading = set(data) == {"slot"}
        if not reading and not listing:
            require(set(data) == {"slot", "revision", "state"} and type(data["revision"]) is int
                    and 0 <= data["revision"] < 2**53, "Invalid revision.")
            state = data["state"]
            require(state is None or isinstance(state, dict) and state.get("editor") in ("legal", "overlay"),
                    "Invalid editor state.")
            payload = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
            require(len(payload.encode()) <= 128 * 1024, "Draft too large.", 413)
        self.limit(env, "autosave", session=session)
        with self.service.transaction() as db:
            require(db.execute("SELECT 1 FROM sessions WHERE digest=? AND expires>?",
                               (session, int(self.service.now()))).fetchone(), "Session expired.", 401)
            # Check access and persist under the same writer lock as draft_lock.
            require(self._lock_state(db, env, session) != "locked", "Unlock your drafts first.", 423)
            if listing:
                rows = db.execute("SELECT slot,revision,updated,json_extract(payload,'$.editor'),"
                                  "json_extract(payload,'$.label') FROM legal_edits "
                                  "WHERE session=? ORDER BY updated DESC,rowid DESC", (session,))
                return {"edits": [dict(slot=k, revision=v, updated=at, editor=e, label=label)
                                  for k, v, at, e, label in rows]}
            row = db.execute("SELECT revision,payload FROM legal_edits WHERE session=? AND slot=?",
                             (session, slot)).fetchone()
            revision = row[0] if row else 0
            if reading:
                return {"revision": revision, "state": json.loads(row[1]) if row else None}
            require(data["revision"] == revision, "Another tab saved a different edit.", 409)
            if state is None:
                db.execute("DELETE FROM legal_edits WHERE session=? AND slot=?", (session, slot))
                return {"revision": 0}
            if not row:
                db.execute("DELETE FROM legal_edits WHERE session IN (SELECT digest FROM sessions WHERE expires<=?)",
                           (int(self.service.now()),))
                count, = db.execute("SELECT count(*) FROM legal_edits WHERE session=?", (session,)).fetchone()
                require(count < 48, "Too many unfinished drafts.", 413)
            db.execute("INSERT OR REPLACE INTO legal_edits VALUES(?,?,?,?,?)",
                       (session, slot, revision+1, payload, int(self.service.now())))
            return {"revision": revision+1}

    def draft_lock(self, env, headers, data):
        """Lock legal APIs only. Never replace the guest identity or move its expiry."""
        session = self._cookie(env, COOKIE)
        require(session, "Open your original workspace.", 401)
        action = data.get("action")
        require(action in ("setup", "lock", "unlock"), "Invalid action.")
        if action == "lock":
            require(set(data) == {"action"}, "Unexpected input.")
        else:
            require(set(data) == {"action", "passphrase"} and isinstance(data["passphrase"], str),
                    "Enter your passphrase.")
            phrase = unicodedata.normalize("NFC", data["passphrase"])
            require(15 <= len(phrase.strip()) and len(phrase) <= 128, "Use 15 to 128 characters.")
        with self.service.transaction() as db:
            row = db.execute("SELECT salt,verifier,revision FROM draft_locks WHERE session=?",
                             (session,)).fetchone()
            require(bool(row) == (action != "setup"), "Refresh the workspace.", 409)
            require(db.execute("SELECT 1 FROM sessions WHERE digest=? AND expires>?",
                               (session, int(self.service.now()))).fetchone(), "Session expired.", 401)
        # Keep expensive verification outside the SQLite writer transaction.
        token = ""
        if action != "lock":
            self.limit(env, "unlock", session=session)
            salt = row[0] if row else secrets.token_bytes(16)
            verifier = hashlib.pbkdf2_hmac("sha256", phrase.encode(), salt, 600000)
            if action == "unlock":
                require(secrets.compare_digest(verifier, row[1]), "Incorrect passphrase.", 403)
                token = secrets.token_urlsafe(32)
        with self.service.transaction() as db:
            require(db.execute("SELECT 1 FROM sessions WHERE digest=? AND expires>?",
                               (session, int(self.service.now()))).fetchone(), "Session expired.", 401)
            if action == "setup":
                changed = db.execute("INSERT OR IGNORE INTO draft_locks VALUES (?,?,?,NULL,1)",
                                     (session, salt, verifier))
            elif action == "lock":
                changed = db.execute("UPDATE draft_locks SET unlocked=NULL, revision=revision+1 WHERE session=?",
                                     (session,))
            else:
                # A concurrent lock must win over an in-flight passphrase check.
                changed = db.execute("UPDATE draft_locks SET unlocked=?, revision=revision+1 "
                                     "WHERE session=? AND revision=?", (token_hash(token), session, row[2]))
            require(changed.rowcount == 1, "Refresh the workspace.", 409)
        age = "" if token else "Max-Age=0; "
        headers.append(("Set-Cookie", f"{DRAFT_COOKIE}={token}; {age}Path=/; Secure; HttpOnly; SameSite=Strict"))
        return {"draftLock": "open" if token else "locked"}

    def enable_badge(self, env, headers):
        # Only an authenticated first-party visit can provision the Pages count.
        # This independent random value cannot authenticate any workspace route.
        now = int(self.service.now())
        with self.service.transaction() as db:
            digest = self._cookie(env, COOKIE)
            row = db.execute("SELECT badge,expires FROM sessions LEFT JOIN badge_sessions ON session=digest "
                             "WHERE digest=? AND expires>?",
                             (digest, now)).fetchone()
            if not row or (row[0] and row[0] == self._cookie(env, BADGE)):
                return
            token = secrets.token_urlsafe(32)
            db.execute("INSERT OR REPLACE INTO badge_sessions VALUES(?,?)", (digest, token_hash(token)))
        headers.append(("Set-Cookie", f"{BADGE}={token}; Max-Age={row[1]-now}; Path=/; Secure; HttpOnly; SameSite=None"))

    def badge_count(self, env):
        digest = self._cookie(env, BADGE)
        if not digest:
            return 0
        with self.service.transaction() as db:
            account = db.execute("SELECT owner, '' FROM sessions JOIN badge_sessions ON session=digest "
                                 "WHERE badge=? AND expires>?",
                                 (digest, int(self.service.now()))).fetchone()
        if not account:
            return 0
        return sum(row["unread"] for row in self.service.listing(account)["submissions"])

    def session(self, env, headers, *, end=False):
        account = self.account(env)
        if account and not end:
            return
        token = ""
        age = 0
        if not end:
            self.limit(env, "session")
            age = LIFETIME
            token = secrets.token_urlsafe(32)
        with self.service.transaction() as db:
            now = int(self.service.now())
            # Empty, anonymous workspaces can be discarded after logout or expiry.
            if end and account:
                db.execute("UPDATE sessions SET expires=? WHERE owner=?", (now, account[0]))
            db.execute("DELETE FROM accounts WHERE id IN (SELECT owner FROM sessions WHERE expires<=?) "
                       "AND id NOT IN (SELECT owner FROM jobs) "
                       "AND id NOT IN (SELECT owner FROM review_accounts) "
                       "AND id NOT IN (SELECT owner FROM opinions)", (now,))
            db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
            db.execute("DELETE FROM badge_sessions WHERE session NOT IN (SELECT digest FROM sessions)")
            db.execute("DELETE FROM draft_locks WHERE session NOT IN (SELECT digest FROM sessions)")
            db.execute("DELETE FROM legal_edits WHERE session NOT IN (SELECT digest FROM sessions)")
            if not end:
                owner = db.execute("INSERT INTO accounts(digest,credit) VALUES(NULL,'')").lastrowid
                db.execute("INSERT INTO sessions VALUES(?,?,?)", (token_hash(token), owner, now + age))
        if end:
            headers.append(("Set-Cookie", f"{BADGE}=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=None"))
        headers.append(("Set-Cookie", f"{COOKIE}={token}; Max-Age={age}; Path=/; Secure; HttpOnly; SameSite=Strict"))
