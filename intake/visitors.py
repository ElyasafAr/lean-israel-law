"""Private browser sessions for the public workspace. Never send their tokens in JSON."""
import hashlib
import ipaddress
import re
import secrets

from .service import require, token_hash

COOKIE = "__Host-volunteer"
BADGE = "__Host-volunteer-count"
CONNECTION = "__Host-legal-connection"
LIFETIME = 90 * 86400
# Rolling windows in seconds, per network and across the service. Deleting cookies
# cannot reset the limits on creating GitHub work or running the prover.
LIMITS = {
    "browse": ((60, 60, 1200),),
    "session": ((600, 8, 100), (86400, 30, 1000)),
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
                CREATE TABLE IF NOT EXISTS legal_grants(digest TEXT PRIMARY KEY, session TEXT NOT NULL, expires INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS legal_connections(
                    digest TEXT PRIMARY KEY, session TEXT NOT NULL, expires INTEGER NOT NULL, pending_until INTEGER);
                CREATE TABLE IF NOT EXISTS requests(kind TEXT, network BLOB, at INTEGER, until INTEGER);
                CREATE INDEX IF NOT EXISTS recent ON requests(kind, at);
                CREATE INDEX IF NOT EXISTS cleanup ON requests(until);
                CREATE INDEX IF NOT EXISTS expiry ON sessions(expires);
            """)
            db.execute("INSERT OR IGNORE INTO visitor_salt VALUES(1,?)", (secrets.token_bytes(32),))
            self.salt = db.execute("SELECT salt FROM visitor_salt WHERE id=1").fetchone()[0]

    def limit(self, env, kind):
        # Only Railway's edge is trusted to supply X-Real-IP. Group IPv6 by /64.
        peer = env.get("HTTP_X_REAL_IP" if self.railway else "REMOTE_ADDR", "")
        try:
            ip = ipaddress.ip_address(peer)
            ip = getattr(ip, "ipv4_mapped", None) or ip
            group = ip.packed[:8]
        except ValueError:
            group = b"unknown"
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

    def account(self, env):
        digest = self._cookie(env, COOKIE)
        if not digest:
            return None
        with self.service.transaction() as db:
            return db.execute("SELECT owner, '' FROM sessions WHERE digest=? AND expires>?",
                              (digest, int(self.service.now()))).fetchone()

    @staticmethod
    def _issue_grant(db, headers, session, expires, now):
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM legal_grants WHERE expires<=?", (now,))
        db.execute("INSERT INTO legal_grants VALUES (?,?,?)", (token_hash(token), session, expires))
        headers.extend([("X-Legal-Access", token), ("X-Legal-Seconds", str(expires - now))])

    def legal_grant(self, env, headers, *, remember=False):
        """Only the first-party consent window can start a new one-hour period."""
        self.limit(env, "browse")
        now = int(self.service.now())
        session = self._cookie(env, COOKIE)
        with self.service.transaction() as db:
            row = db.execute("SELECT expires FROM sessions WHERE digest=? AND expires>?", (session, now)).fetchone()
            require(row, "Open a workspace first.", 401)
            expires = min(row[0], now + 3600)
            self._issue_grant(db, headers, session, expires, now)
            if remember:
                # Exchange once under the Pages top-level site, where the cookie will be used.
                pair = secrets.token_urlsafe(32)
                db.execute("DELETE FROM legal_connections WHERE expires<=? OR pending_until<=?", (now, now))
                db.execute("INSERT INTO legal_connections VALUES (?,?,?,?)",
                           (token_hash(pair), session, expires, now + 60))
                headers.append(("X-Legal-Pair", pair))

    def legal_connection(self, env, headers, data):
        """Exchange consent, resume a document or revoke Pages access. Never create a guest."""
        self.limit(env, "browse")
        now = int(self.service.now())
        grant = env.get("HTTP_X_LEGAL_ACCESS", "")
        flags = "Path=/; Secure; HttpOnly; SameSite=None; Partitioned"
        with self.service.transaction() as db:
            if set(data) == {"disconnect"} and data["disconnect"] is True:
                row = db.execute("SELECT session FROM legal_grants WHERE digest=? AND expires>?",
                                 (token_hash(grant), now)).fetchone()
                require(row, "Connection expired.", 401)
                db.execute("DELETE FROM legal_connections WHERE session=?", row)
                db.execute("DELETE FROM legal_grants WHERE session=?", row)
                headers.append(("Set-Cookie", f"{CONNECTION}=; Max-Age=0; {flags}"))
                return
            require(not grant, "Unexpected grant.", 403)
            if data:
                require(set(data) == {"pair"} and isinstance(data["pair"], str) and
                        re.fullmatch(r"[A-Za-z0-9_-]{43}", data["pair"]), "Invalid connection.")
                digest = token_hash(data["pair"])
            else:
                digest = self._cookie(env, CONNECTION)
            row = db.execute("SELECT c.session,c.expires,c.pending_until FROM legal_connections c "
                             "JOIN sessions s ON c.session=s.digest WHERE c.digest=? AND c.expires>? AND s.expires>?",
                             (digest, now, now)).fetchone()
            if data:
                require(row and row[2] and row[2] > now, "Consent expired.", 401)
                token = secrets.token_urlsafe(32)
                db.execute("UPDATE legal_connections SET digest=?,pending_until=NULL WHERE digest=?",
                           (token_hash(token), digest))
                headers.append(("Set-Cookie", f"{CONNECTION}={token}; Max-Age={row[1]-now}; {flags}"))
            elif row and row[2] is None:
                self._issue_grant(db, headers, row[0], row[1], now)

    def legal_account(self, token):
        require(re.fullmatch(r"[A-Za-z0-9_-]{43}", token), "Reconnect your workspace.", 401)
        now = int(self.service.now())
        with self.service.transaction() as db:
            account = db.execute("SELECT s.owner, '' FROM sessions s JOIN legal_grants g ON g.session=s.digest "
                                 "WHERE g.digest=? AND g.expires>? AND s.expires>?",
                                 (token_hash(token), now, now)).fetchone()
        require(account, "Reconnect your workspace.", 401)
        return account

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
            db.execute("DELETE FROM legal_connections WHERE session NOT IN (SELECT digest FROM sessions)")
            db.execute("DELETE FROM legal_grants WHERE session NOT IN (SELECT digest FROM sessions)")
            if not end:
                owner = db.execute("INSERT INTO accounts(digest,credit) VALUES(NULL,'')").lastrowid
                db.execute("INSERT INTO sessions VALUES(?,?,?)", (token_hash(token), owner, now + age))
        if end:
            headers.append(("Set-Cookie", f"{BADGE}=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=None"))
        headers.append(("Set-Cookie", f"{COOKIE}={token}; Max-Age={age}; Path=/; Secure; HttpOnly; SameSite=Strict"))
