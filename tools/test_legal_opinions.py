"""Exercise both legal paths through the real public-session WSGI boundary."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from intake import opinions, layers, receipts
from intake.service import Service
from intake.web import Application
import contribute


class Backend:
    demo = False


class TestOpinions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queue = contribute.inventory()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "data.sqlite"
        self.service = Service(self.path, Backend(), queue=self.queue)
        self.app = Application(self.service, public=True, legal=True)
        self.staff = opinions.invite(self.service)[1]
        self.person = self.guest()
        self.peer = self.guest()
        self.form = dict(track="statute", target=opinions.QUESTION, position="omission", language="he",
                         opinion="חסר תנאי", citation="", pins=[])

    def call(self, path, data=None, cookie="", key="", status=200, origin="https://example.org",
             method=None, extra=None):
        raw = json.dumps(data).encode()
        path, _, query = path.partition("?")
        env = dict(QUERY_STRING=query, PATH_INFO=path, REQUEST_METHOD=method or ("GET" if data is None else "POST"),
                   CONTENT_TYPE="application/json", CONTENT_LENGTH=str(len(raw)), HTTP_COOKIE=cookie,
                   HTTP_ORIGIN=origin, HTTP_HOST="example.org", REMOTE_ADDR="127.0.0.1")
        env.update(extra or {})
        if key:
            env["HTTP_AUTHORIZATION"] = "Bearer " + key
        env.update({"wsgi.input": io.BytesIO(raw), "wsgi.url_scheme": "https"})
        response = []
        payload, = self.app(env, lambda code, headers: response.append((int(code[:3]), dict(headers))))
        code, self.headers = response[0]
        self.assertEqual(status, code, payload)
        self.assertEqual(self.headers["Cache-Control"], "no-store")
        return json.loads(payload)

    def guest(self):
        self.call("/session", {})
        return self.headers["Set-Cookie"].split(";")[0]

    def test_legal_access_is_first_party_only(self):
        from intake.web import PAGES
        self.app.visitors.railway = True
        original = self.call("/opinions", self.form, self.person, status=201)
        legacy = {"HTTP_X_LEGAL_ACCESS": "a"*43}
        connection = "__Host-legal-connection=" + "b"*43
        preflight = dict(HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
                         HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,x-legal-access")
        for origin in (PAGES, "https://other.github.io", "null"):
            for path in ("/mode", "/legal/context", "/legal/sections", "/legal/access", "/legal/connection",
                         "/opinions", "/opinions/from-link", "/opinions/overlay", "/opinions/overlay/shared",
                         "/opinions/inbox", "/opinions/"+original["id"]+"/withdraw"):
                for method, extra in (("GET", legacy), ("POST", legacy), ("OPTIONS", preflight)):
                    self.call(path, {}, self.person+"; "+connection, origin=origin, method=method,
                              extra=extra, status=403)
                    for header in ("Access-Control-Allow-Origin", "Access-Control-Allow-Credentials",
                                   "X-Legal-Access", "X-Legal-Pair", "Set-Cookie"):
                        self.assertNotIn(header, self.headers)
        self.call("/opinions", cookie=self.person, origin="", extra=legacy, status=403)
        self.call("/opinions", cookie=self.person, origin="", extra={"HTTP_SEC_FETCH_SITE":"cross-site"}, status=403)
        self.call("/opinions", cookie=connection, status=401)
        self.call("/opinions", origin=PAGES, key=self.staff, status=403)
        self.call("/legal/connect", status=410)
        self.call("/connect.js", status=410)
        self.call("/legal/connection", {}, connection, status=410)
        self.call("/legal/access", {"remember": True}, self.person, status=410)
        self.assertEqual(self.call("/opinions", cookie=self.peer)["items"], [])
        saved = self.call("/opinions", cookie=self.person, origin="")["items"]
        self.assertEqual(saved[0]["id"], original["id"])
        self.assertEqual(self.headers["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertEqual(self.headers["Cross-Origin-Opener-Policy"], "same-origin")
        self.assertIn("frame-ancestors 'none'", self.headers["Content-Security-Policy"])
        self.assertNotIn("Access-Control-Allow-Origin", self.headers)

    def test_upgrade_retires_pages_permissions_and_preserves_guest_drafts(self):
        from intake.visitors import Visitors
        from intake.service import token_hash
        original = self.call("/opinions", self.form, self.person, status=201)
        session = token_hash(self.person.split("=")[1])
        expiry = int(self.service.now()) + 3600
        with self.service.transaction() as db:
            db.execute("CREATE TABLE legal_grants(digest TEXT PRIMARY KEY, session TEXT, expires INTEGER)")
            db.execute("CREATE TABLE legal_connections(digest TEXT PRIMARY KEY, session TEXT, expires INTEGER, pending_until INTEGER)")
            db.execute("INSERT INTO legal_grants VALUES(?,?,?)", (token_hash("a"*43), session, expiry))
            db.execute("INSERT INTO legal_connections VALUES(?,?,?,NULL)", (token_hash("b"*43), session, expiry))
        self.app.visitors = Visitors(self.service, railway=True)
        with self.service.transaction() as db:
            self.assertFalse(db.execute("SELECT * FROM legal_grants").fetchall())
            self.assertFalse(db.execute("SELECT * FROM legal_connections").fetchall())
        self.assertEqual(self.call("/opinions", cookie=self.person)["items"][0]["id"], original["id"])
        self.assertEqual(self.call("/opinions", cookie=self.peer)["items"], [])

    def test_draft_lock_preserves_drafts_and_rejects_old_unlock_cookies(self):
        original = self.call("/opinions", self.form, self.person, status=201)
        path = "/opinions/" + original["id"]
        phrase = "משפט בדיקה ארוך שרק אני מכירה"
        setup = dict(action="setup", passphrase=phrase)
        unlock = dict(action="unlock", passphrase=phrase)
        endpoint = "/legal/lock"
        self.assertEqual(self.call("/mode", cookie=self.person)["draftLock"], "off")
        self.call(endpoint, setup, status=401)
        self.call(endpoint, setup, self.person, origin="https://matanpaul.github.io", status=403)
        self.call(endpoint, setup, self.person, extra={"HTTP_SEC_FETCH_SITE": "cross-site"}, status=403)
        self.call(endpoint, dict(action="setup", passphrase="short"), self.person, status=400)
        self.assertEqual(self.call(endpoint, setup, self.person), {"draftLock": "locked"})
        self.assertIn("Max-Age=0", self.headers["Set-Cookie"])
        self.call(endpoint, dict(setup, passphrase="a different secret phrase"), self.person, status=409)
        self.call("/session", {}, self.person)
        self.assertNotIn("Set-Cookie", self.headers)
        self.assertEqual(self.call("/mode", cookie=self.person)["draftLock"], "locked")
        for route in ("/opinions", "/opinions/overlay", "/opinions/overlay/shared"):
            self.call(route, cookie=self.person, status=423)
        for route in ("/opinions", path, path+"/withdraw", path+"/respond", path+"/relations",
                      "/opinions/from-link", "/opinions/overlay", "/opinions/overlay/shared"):
            self.call(route, {}, self.person, status=423)
        self.call(endpoint, dict(unlock, passphrase=phrase+"x"), self.person, status=403)
        self.assertNotIn("Set-Cookie", self.headers)
        self.assertEqual(self.call(endpoint, unlock, self.person), {"draftLock": "open"})
        cookie = self.headers["Set-Cookie"]
        for attr in ("__Host-legal-unlock=", "Secure", "HttpOnly", "SameSite=Strict", "Path=/"):
            self.assertIn(attr, cookie)
        self.assertNotIn("Max-Age", cookie)
        access = cookie.split(";")[0]
        self.assertNotIn(phrase.encode(), self.path.read_bytes())
        self.assertNotIn(access.split("=")[1].encode(), self.path.read_bytes())
        self.call("/opinions", cookie=access, status=401)
        self.call("/opinions", cookie=self.person, status=423)
        self.assertEqual(self.call("/opinions", cookie=self.peer+"; "+access)["items"], [])
        combined = self.person+"; "+access
        self.assertEqual(self.call("/mode", cookie=combined)["draftLock"], "open")
        self.assertEqual(self.call("/opinions", cookie=combined)["items"][0]["id"], original["id"])
        self.call(endpoint, {"action": "lock"}, combined)
        self.call("/opinions", cookie=combined, status=423)
        self.call(endpoint, unlock, self.person)
        fresh = self.headers["Set-Cookie"].split(";")[0]
        self.assertNotEqual(fresh, access)
        self.call("/opinions", cookie=combined, status=423)
        self.assertEqual(self.call("/opinions", cookie=self.person+"; "+fresh)["items"][0]["opinion"],
                         self.form["opinion"])

    def test_draft_lock_preserves_expiry_and_limits_attempts(self):
        from intake.visitors import LIFETIME
        self.assertEqual(LIFETIME, 90*86400)
        endpoint = "/legal/lock"
        phrase = "a unique test passphrase"
        self.call(endpoint, dict(action="setup", passphrase=phrase), self.person)
        for i in range(9):
            self.call(endpoint, dict(action="unlock", passphrase=phrase+"wrong"), self.person, status=403)
        self.call(endpoint, dict(action="unlock", passphrase=phrase), self.person, status=429)
        # A second browser in the same office can still unlock its own workspace.
        self.call(endpoint, dict(action="setup", passphrase=phrase), self.peer)
        self.call(endpoint, dict(action="unlock", passphrase=phrase), self.peer)
        with self.service.transaction() as db:
            expiry = db.execute("SELECT MIN(expires) FROM sessions").fetchone()[0]
        with patch.object(self.service, "now", return_value=expiry-1):
            self.call(endpoint, dict(action="unlock", passphrase=phrase), self.person)
            combined = self.person+"; "+self.headers["Set-Cookie"].split(";")[0]
            self.call("/opinions", cookie=combined)
        with patch.object(self.service, "now", return_value=expiry):
            self.call("/opinions", cookie=combined, status=401)
            self.call(endpoint, dict(action="unlock", passphrase=phrase), combined, status=401)

    def test_autosaves_are_private_versioned_and_separate_from_opinions(self):
        endpoint = "/legal/autosave"
        slot = "a"*32
        value = {"editor": "legal", "writing": {"opinion": {"opinion": "טיוטה פרטית"}}}
        data = dict(slot=slot, revision=0, state=value)
        self.call(endpoint, data, status=401)
        self.call(endpoint, data, self.person, origin="https://matanpaul.github.io", status=403)
        self.call(endpoint, data, self.person, extra={"HTTP_SEC_FETCH_SITE": "cross-site"}, status=403)
        self.call(endpoint, dict(data, slot="bad"), self.person, status=400)
        self.call(endpoint, dict(data, state={"editor":"review"}), self.person, status=400)
        self.call(endpoint, dict(data, state=dict(value, text="a"*135000)), self.person, status=413)
        self.assertEqual(self.call(endpoint, data, self.person), {"revision":1})
        self.assertEqual(self.call(endpoint, {"slot":slot}, self.person), {"revision":1,"state":value})
        self.assertEqual(self.call(endpoint, {"slot":slot}, self.peer), {"revision":0,"state":None})
        self.assertEqual(self.call(endpoint, {"list":True}, self.peer)["edits"], [])
        self.call(endpoint, dict(data, state=None), self.person, status=409)
        self.call(endpoint, dict(data, revision=1, state=None), self.peer, status=409)
        self.call(endpoint, dict(data, revision=1), self.person)
        self.assertEqual(self.call(endpoint, {"list":True}, self.person)["edits"][0]["revision"], 2)
        self.assertEqual(self.call("/opinions", cookie=self.person)["items"], [])
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"], [])
        self.call(endpoint, dict(data, revision=2, state=None), self.person)
        self.assertEqual(self.call(endpoint, {"list":True}, self.person)["edits"], [])

    def test_autosave_requires_unlock_and_expires_with_original_profile(self):
        endpoint = "/legal/autosave"
        value = {"editor":"overlay", "notes":[["case", "תיקון"]]}
        data = dict(slot="b"*32, revision=0, state=value)
        phrase = "a unique test phrase"
        self.call(endpoint, data, self.person)
        self.call("/legal/lock", dict(action="setup", passphrase=phrase), self.person)
        for payload in ({"list":True}, {"slot":data["slot"]}, dict(data, revision=1), dict(data, revision=1, state=None)):
            self.call(endpoint, payload, self.person, status=423)
        self.call("/legal/lock", dict(action="unlock", passphrase=phrase), self.person)
        combined = self.person+"; "+self.headers["Set-Cookie"].split(";")[0]
        self.assertEqual(self.call(endpoint, {"slot":data["slot"]}, combined)["state"], value)
        with patch.object(self.service, "now", return_value=self.service.now()+90*86400):
            self.call(endpoint, {"list":True}, combined, status=401)
        self.call("/session", {}, combined, method="DELETE")
        self.call(endpoint, {"list":True}, combined, status=401)
        with self.service.transaction() as db:
            self.assertFalse(db.execute("SELECT * FROM legal_edits").fetchall())

    def test_private_and_distinct(self):
        self.assertEqual(self.call("/legal/context")["source"], opinions.SOURCE)
        self.call("/opinions", self.form, status=401)
        self.call("/opinions", self.form, self.person, status=403, origin="https://other.org")
        first = self.call("/opinions", self.form, self.person, status=201)
        self.assertIsNone(first["case"])
        second = self.call("/opinions", dict(self.form, track="judgment", position="separate",
                                            pins=["Barak 27"]), self.person, status=201)
        self.assertEqual(second["case"], "CA 2643/97")
        self.assertEqual(first["draft"], second["draft"])
        self.assertEqual(self.call("/opinions", cookie=self.peer)["items"], [])
        self.call("/opinions/inbox", cookie=self.person, status=403)
        self.assertEqual(len(self.call("/opinions/inbox", key=self.staff)["items"]), 2)
        self.assertFalse(self.service.work())
        with self.service.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM jobs").fetchone()[0], 0)

    def test_feedback_revision_and_withdrawal(self):
        record = self.call("/opinions", self.form, self.person, status=201)
        path = "/opinions/" + record["id"]
        decision = dict(action="model_review", version=1, feedback="Which facts matter?")
        self.call(path + "/triage", decision, self.peer, status=403)
        self.call(path + "/triage", decision, key=self.staff)
        self.call(path + "/triage", decision, key=self.staff, status=409)
        self.assertEqual(self.call("/opinions", cookie=self.person)["items"][0]["state"], "model_review")
        self.call(path, dict(self.form, version=1), self.person, status=409)
        update = self.call(path, dict(self.form, version=2, opinion="revised"), self.person)
        self.assertEqual((update["feedback"], update["state"]), ("", "pending"))
        self.call(path + "/withdraw", dict(version=3), self.peer, status=404)
        self.call(path + "/withdraw", dict(version=3), self.person)
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"], [])

    def test_invalid_and_stale(self):
        for bad in [dict(position="qualify"), dict(opinion="  "), dict(opinion="a"*5001),
                    dict(pins=["Order"]), dict(approved=True), dict(track="invalid")]:
            self.call("/opinions", dict(self.form, **bad), self.person, status=400)
        self.call("/opinions", dict(self.form, target="old"), self.person, status=409)
        with patch.object(opinions, "DRAFT", "old"):
            self.call("/opinions", self.form, self.person, status=409)
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"], [])

    def test_disabled_and_no_self_review(self):
        record = self.call("/opinions", self.form, key=self.staff, status=201)
        self.call("/opinions/"+record["id"]+"/triage",
                  dict(action="retain", version=1, feedback="test"), key=self.staff, status=403)
        self.app = Application(self.service, public=True)
        self.call("/opinions", self.form, self.person, status=404)

    def test_proposal_and_author_response(self):
        form = dict(self.form, track="judgment", position="separate", pins=["Barak 27"])
        r = self.call("/opinions", form, self.person, status=201)
        path = "/opinions/" + r["id"]
        digest = self.service.gantz["digest"]
        self.assertEqual(r["comparison"], self.service.gantz)
        proposal = dict(version=1, digest=digest)
        self.call(path+"/propose", proposal, key=self.staff, status=409)
        decision = dict(version=1, action="model_review", feedback="Consider the remedy separately.")
        preview = self.call(path+"/triage", decision, key=self.staff)["preview"]
        self.assertEqual(preview["baselineExamples"], 13)
        self.assertEqual([x["result"] for x in preview["cases"]],
                         ["barSupported", "notEstablished", "notEstablished", "needsFinding", "outsideSlice",
                          "notEstablished", "needsFinding"])
        self.assertEqual([x["id"] for x in preview["cases"] if x["result"] != x["alternative"]], ["possession"])
        self.assertNotIn("preview", self.call("/opinions", cookie=self.person)["items"][0])
        proposal.update(version=2)
        self.call(path+"/propose", proposal, self.peer, status=403)
        self.call(path+"/propose", dict(proposal, digest="changed"), key=self.staff, status=409)
        self.assertEqual(self.call(path+"/propose", proposal, key=self.staff)["comparison"], preview)
        reply = dict(version=3, digest=digest, answer="evidence", why="")
        self.call(path+"/respond", reply, self.peer, status=404)
        self.call(path+"/respond", reply, key=self.staff, status=404)
        self.call(path+"/respond", dict(reply, answer="revise"), self.person, status=400)
        self.call(path+"/respond", reply, self.person)
        self.call(path+"/respond", reply, self.person, status=409)
        row = self.call("/opinions/inbox", key=self.staff)["items"][0]
        self.assertEqual(row["confirmation"]["answer"], "evidence")
        with patch.dict(self.service.gantz, digest="replacement"):
            stale = self.call("/opinions", cookie=self.person)["items"][0]
            self.assertTrue(stale["stale"])
            self.assertNotIn("confirmation", stale)
            self.assertNotIn("comparison", stale)
        edited = self.call(path, dict(form, version=4, opinion="updated"), self.person)
        self.assertEqual(edited["state"], "model_review")
        self.assertEqual(edited["proposal"], digest)
        self.assertNotIn("confirmation", edited)
        self.assertFalse(self.service.work())

    def test_statutory_opinion_never_gets_judgment(self):
        r = self.call("/opinions", self.form, self.person, status=201)
        path = "/opinions/" + r["id"]
        decision = dict(version=1, action="model_review", feedback="A statutory question.")
        self.assertNotIn("preview", self.call(path+"/triage", decision, key=self.staff))
        self.call(path+"/propose", dict(version=2, digest=self.service.gantz["digest"]),
                  key=self.staff, status=409)

    def test_unverified_candidate_stays_out_of_intake(self):
        from intake import gantz
        with patch.object(gantz, "lean", return_value=["disagreement"]):
            with self.assertLogs(level="WARNING"):
                self.app = Application(self.service, public=True, legal=True)
        self.assertIsNone(self.service.gantz)
        form = dict(self.form, track="judgment", position="separate")
        r = self.call("/opinions", form, self.person, status=201)
        path = "/opinions/" + r["id"]
        decision = dict(version=1, action="model_review", feedback="Testing only.")
        self.assertNotIn("preview", self.call(path+"/triage", decision, key=self.staff))
        self.call(path+"/propose", dict(version=2, digest="old"), key=self.staff, status=409)

    def link(self, effect="require"):
        draft = self.call("/legal/sections?key=R2974734L50")
        return dict(track="link", language="he", position=effect, court="Synthetic court",
                    case="TEST 1/23", date="2023-01-01", citation="Judge, paragraph 2",
                    opinion="Synthetic feedback", condition="Example finding" if effect != "note" else "",
                    consequence="Independent ground" if effect == "separate" else "",
                    **{k: draft[k] for k in ("source", "target", "draft")})

    def test_law_first_automated_roundtrip(self):
        items = self.call("/legal/sections?q=R2974734L50&section=12")["items"]
        self.assertEqual([r["key"] for r in items], ["R2974734L50"])
        self.call("/legal/sections?key=../bad", status=404)
        form = self.link("exclude")
        form["condition"] = "אישור מיוחד #eval malicious"
        r = self.call("/opinions", form, self.person, status=201)
        self.assertEqual(r["state"], "checking")
        self.assertTrue(layers.work(self.service))
        self.assertFalse(layers.work(self.service))
        row = self.call("/opinions", cookie=self.person)["items"][0]
        model = row["comparison"]
        self.assertEqual([c["result"] for c in model["cases"]], [False, True, None, False, False, False])
        self.assertNotIn("malicious", layers.candidate(self.service, form)[0])
        self.assertEqual(self.call("/opinions", cookie=self.peer)["items"], [])
        path = "/opinions/" + r["id"]
        reply = dict(version=2, digest=model["digest"], answer="match", why="")
        self.call(path+"/respond", reply, self.peer, status=404)
        self.call(path+"/respond", dict(reply, answer="required"), self.person, status=400)
        self.call(path+"/respond", dict(reply, digest="old"), self.person, status=409)
        self.call(path+"/respond", reply, self.person)
        item = self.call("/opinions/inbox", key=self.staff)["items"][0]
        self.assertEqual(item["confirmation"]["answer"], "match")
        edited = self.call(path, dict(form, condition="Another finding", version=3), self.person)
        self.assertEqual(edited["state"], "checking")
        self.assertNotIn("confirmation", edited)
        self.assertFalse(self.service.work())

    def test_statute_and_independent_effects(self):
        for form, expected in [
            (dict(self.form, operation="require", condition="Another fact"),
             [True, False, None, False, False, False]),
            (self.link("separate"), [True, False, None, True, False, None])
        ]:
            self.call("/opinions", form, self.person, status=201)
            self.assertTrue(layers.work(self.service))
            item = self.call("/opinions", cookie=self.person)["items"][0]
            self.assertEqual([c["result"] for c in item["comparison"]["cases"]], expected)
            self.assertEqual(item["case"], form.get("case"))
        note = self.call("/opinions", self.link("note"), self.person, status=201)
        self.assertTrue(note["comparison"]["noteOnly"])
        section = "?section=R2974734L50"
        self.assertEqual(len(self.call("/opinions" + section, cookie=self.person)["items"]), 2)
        self.assertEqual(self.call("/opinions/inbox" + section, key=self.staff)["items"], [])
        self.call("/opinions/" + note["id"] + "/respond",
                  dict(version=note["version"], digest=note["comparison"]["digest"], answer="match", why=""),
                  self.person)
        self.assertEqual([r["id"] for r in self.call("/opinions/inbox" + section, key=self.staff)["items"]],
                         [note["id"]])
        self.assertEqual(self.call("/opinions" + section, cookie=self.peer)["items"], [])
        self.assertEqual(self.call("/opinions?section=" + opinions.KEY, cookie=self.person)["items"], [])
        self.assertFalse(layers.work(self.service))

    def test_changed_and_withdrawn_while_proving(self):
        form = self.link()
        item = self.call("/opinions", form, self.person, status=201)
        path = "/opinions/" + item["id"]

        def edit(source):
            self.call(path, dict(form, version=1, condition="Updated"), self.person)
            return []

        def withdraw(source):
            self.call(path+"/withdraw", dict(version=2), self.person)
            return []

        with patch.object(layers, "lean", side_effect=edit):
            self.assertTrue(layers.work(self.service))
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual((row["condition"], row["state"]), ("Updated", "checking"))
        with patch.object(layers, "lean", side_effect=withdraw):
            self.assertTrue(layers.work(self.service))
        self.assertEqual(self.call("/opinions", cookie=self.person)["items"], [])

    def test_link_rejects_stale_invalid_and_unchecked(self):
        form = self.link()
        for change in (dict(date="2024-02-31"), dict(citation=""), dict(court=""), dict(condition=""),
                       dict(position="separate"), dict(position="arbitrary"), dict(proposal="injected")):
            self.call("/opinions", dict(form, **change), self.person, status=400)
        self.call("/opinions", dict(form, draft="changed"), self.person, status=409)
        self.call("/opinions", form, self.person, status=201)
        with patch.object(layers, "lean", return_value=["failed"]):
            self.assertTrue(layers.work(self.service))
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual(row["state"], "unchecked")
        self.assertNotIn("comparison", row)

    def test_ai_confirmation_and_retranslation(self):
        from intake import gantz_ai
        form = dict(self.form, track="judgment", position="translate",
                    opinion="תפיסת חזקה אינה תנאי הכרחי. #eval malicious")
        self.call("/opinions", form, self.person, status=409)
        self.service.gantz_ai = True
        self.call("/opinions", dict(form, interpretation={}), self.person, status=400)
        self.call("/opinions", dict(form, opinion="English only"), self.person, status=400)
        row = self.call("/opinions", form, self.person, status=201)
        self.assertEqual(row["state"], "checking")
        path = "/opinions/" + row["id"]
        with patch.object(gantz_ai, "infer", return_value={"possession": ["optional", 1]}) as infer:
            self.assertTrue(layers.work(self.service))
            infer.assert_called_once_with(form["opinion"])
        first = self.call("/opinions", cookie=self.person)["items"][0]["comparison"]
        self.assertEqual(first["evidence"]["possession"]["quote"], "תפיסת חזקה אינה תנאי הכרחי.")
        self.assertEqual([c["result"] for c in first["cases"][1:3]], ["barSupported", "barSupported"])
        self.assertNotIn("malicious", first["code"])
        self.assertIn("theorem priorityUnchanged", first["code"])
        self.assertEqual(self.call("/opinions", cookie=self.peer)["items"], [])
        answer = dict(version=2, digest=first["digest"], answer="match", why="")
        self.call(path+"/respond", answer, self.peer, status=404)
        self.call(path+"/respond", dict(answer, answer="evidence"), self.person, status=400)
        self.call(path+"/respond", answer, self.person)
        saved = self.call("/opinions/inbox", key=self.staff)["items"][0]
        self.assertEqual(saved["confirmation"]["answer"], "match")
        row = self.call(path, dict(form, version=3, opinion="תפיסת חזקה היא תנאי הכרחי."), self.person)
        self.assertNotIn("confirmation", row)
        with patch.object(gantz_ai, "infer", return_value={"possession": ["required", 1]}):
            self.assertTrue(layers.work(self.service))
        second = self.call("/opinions", cookie=self.person)["items"][0]["comparison"]
        self.assertNotEqual(first["digest"], second["digest"])
        self.assertEqual([c["result"] for c in second["cases"][1:3]], ["notEstablished", "needsFinding"])
        self.assertEqual([c["priority"] for c in first["cases"]], [c["priority"] for c in second["cases"]])
        self.call(path+"/respond", dict(answer, version=5), self.person, status=409)
        self.assertFalse(self.service.work())

    def test_ai_abstains_and_validates_output(self):
        from intake import gantz_ai
        extract = gantz_ai.extract
        required = dict(possession=["required", 1])
        self.assertFalse(extract("האם חזקה היא תנאי?", required))
        self.assertFalse(extract("תפיסת חזקה אינה תנאי הכרחי.", required))
        self.assertFalse(extract("תפיסת חזקה היא תנאי הכרחי. תפיסת חזקה אינה הכרחית.", required))
        self.assertFalse(extract("הרוכש הראשון לא רשם הערת אזהרה.", dict(note=["required", 1])))
        self.assertFalse(extract("הרוכש השני בדק את המרשם.", required))
        for bad in ({"code": "sorry"}, {"possession": ["required", -1]},
                    {"possession": ["eval", 1]}, {"possession": ["required", True]}):
            with self.assertRaises(ValueError):
                extract("חזקה", bad)
        self.service.gantz_ai = True
        form = dict(self.form, track="judgment", position="translate", opinion="האם חזקה היא תנאי?")
        self.call("/opinions", form, self.person, status=201)
        with patch.object(gantz_ai, "infer", return_value=required), patch.object(layers, "lean") as prover:
            self.assertTrue(layers.work(self.service))
            prover.assert_not_called()
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual(row["state"], "clarify")
        self.assertNotIn("proposal", row)
        self.assertNotIn("comparison", row)

    def test_ai_multiple_conditions_and_failed_proof(self):
        from intake import gantz_ai
        self.service.gantz_ai = True
        opinion = "בדיקת המרשם היא תנאי הכרחי. רישום הערה על ידי השני אינו תנאי הכרחי."
        form = dict(self.form, track="judgment", position="translate", opinion=opinion)
        raw = dict(search=["required", 1], note=["optional", 2])
        with patch.object(gantz_ai, "infer", return_value=raw):
            self.call("/opinions", form, self.person, status=201)
            self.assertTrue(layers.work(self.service))
            row = self.call("/opinions", cookie=self.person)["items"][0]
            results = {c["id"]: c["result"] for c in row["comparison"]["cases"]}
            self.assertEqual(results["search"], "notEstablished")
            self.assertEqual(results["note"], "barSupported")
            self.assertNotIn("possession", results)
            self.call("/opinions", form, self.person, status=201)
            with patch.object(layers, "lean", return_value=["disagreement"]):
                self.assertTrue(layers.work(self.service))
            row = self.call("/opinions", cookie=self.person)["items"][0]
            self.assertEqual(row["state"], "unchecked")
            self.assertNotIn("comparison", row)

    def inferred(self, key="R2974734L50", text="פיצויים ייפסקו רק אם הצד השני הסתמך על ההבטחה."):
        info = self.call("/legal/sections?key="+key)
        return dict(track="link", position="infer", language="he",
                    court="Synthetic court", case="TEST 101/23", citation="Test paragraph 4",
                    date="2023-02-01", reference="https://example.org/synthetic", passage=text, opinion="",
                    **{k: info[k] for k in ("target", "source", "draft")})

    def test_public_link_to_private_grounded_duty(self):
        from intake import judgment_url, obligations
        self.service.section_ai = self.service.ruling_ai = True
        reference = "https://bagats.org.il/judgments/העליון/בגץ-110-03.html"
        form = dict(reference=reference, language="he")
        page = """<time datetime="2003-02-01">date</time>
        <p>outside the full judgment</p>
        <div class="full-text-body">
        בבית המשפט העליון
        בג&#34;ץ 110/03
        פסק-דין
        <script>ignore me</script>
        1. נא לדון בסעיף 9(ב)(3) לחוק ביטוח בריאות ממלכתי.
        5. איזון תקציבי של קופות החולים נזכר בסעיף 32(ב) לחוק הבריאות.
        6. מועצת הבריאות פעלה לפי סעיף 9(ב)(3) לחוק הבריאות.
        8. מורים אנו את שר הבריאות ושר האוצר לדון בהמלצת מועצת הבריאות, ולפרסם החלטה.
        יש לבצע את הצו תוך חודשיים מהיום.
        המשיבים ישלמו הוצאות.
        </div>"""
        path = "/opinions/from-link"
        with patch.object(judgment_url, "download", return_value=page) as download:
            self.call(path, form, status=401)
            self.call(path, form, self.person, origin="https://example.com", status=403)
            self.call(path, dict(form, generatedRelations=True), self.person, status=400)
            download.assert_not_called()
            saved = self.call(path, form, self.person, status=201)
        self.assertEqual(saved["target"], "R3081404L199")
        self.assertEqual(saved["case"], 'בג"ץ 110/03')
        self.assertEqual(saved["date"], "2003-02-01")
        self.assertEqual(saved["citation"], "פסקאות 5, 6, 8")
        self.assertEqual(saved["imported"]["paragraphs"], ["5", "6", "8", "8"])
        for unwanted in ("outside", "ignore me", "ישלמו הוצאות"):
            self.assertNotIn(unwanted, saved["passage"])
        self.assertFalse(saved["opinion"])
        self.assertNotIn("sharePassage", saved)

        def model(prompt, request):
            if prompt == obligations.PROMPT:
                self.assertIn("מועצת הבריאות", request["law"])
                return dict(order=3, deadline=4)
            # A bare word overlap must not attach the order to the spending rule.
            return dict(matches=[dict(id=1, role="context"), dict(id=2, role="separate")])

        with patch.object(obligations.local_ai, "infer", side_effect=model):
            self.assertTrue(layers.work(self.service))
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual([x["effect"] for x in row["relations"]], ["separate", "keep"])
        self.assertIn("חודשיים", row["relations"][0]["result"])
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"], [])
        self.assertEqual(self.call("/opinions", cookie=self.peer)["items"], [])
        self.call("/opinions/"+saved["id"]+"/withdraw", dict(version=row["version"]), self.person)

    def test_link_rejects_unsupported_or_incomplete_sources(self):
        from intake import judgment_url
        from intake.service import Error
        from urllib.parse import quote
        self.service.section_ai = self.service.ruling_ai = True
        path = "/judgments/העליון/בגץ-110-03.html"
        url = "https://bagats.org.il"+path
        self.assertEqual(judgment_url.location("https://bagats.org.il"+quote(path)+"#raw-judgment-text"), path)
        for bad in ("http://bagats.org.il"+path, "https://example.com"+path, url+"?id=2",
                    url.replace("העליון", ".."), url.replace("העליון", "%2F"), url.replace(".html", ".pdf")):
            with self.assertRaises(Error):
                judgment_url.location(bad)
        with patch.object(judgment_url, "download", return_value="<p>Summary only</p>"):
            self.call("/opinions/from-link", dict(language="he", reference=url), self.person, status=422)
        with patch.object(judgment_url, "HTTPSConnection") as client:
            client.return_value.getresponse.return_value.status = 302
            with self.assertRaises(Error):
                judgment_url.download(path)
            client.return_value.request.assert_called_once()
            client.return_value.close.assert_called_once()
        with self.assertRaises(Error):
            judgment_url.principal(self.service, "העתירה נדחתה מחמת שיהוי")
        self.assertEqual(judgment_url.principal(self.service, "לפי סעיף 9 לחוק המקרקעין."), opinions.KEY)
        self.assertEqual(self.call("/opinions", cookie=self.person)["items"], [])

    def generate_duty(self):
        from intake import obligations, ruling_ai
        self.service.section_ai = self.service.ruling_ai = True
        form = self.inferred("R3081404L548",
            "סעיף 32(ב) עוסק באיזון תקציבי. סעיף 9(ב)(3) עוסק בהמלצת מועצת הבריאות. "
            "מורים אנו את שר הבריאות לדון בהמלצת מועצת הבריאות, ולנמק את החלטתו. "
            "השר רשאי לבקש מידע. יש לבצע את הצו תוך חודשיים מהיום.")
        saved = self.call("/opinions", form, self.person, status=201)
        path = "/opinions/" + saved["id"]
        def model(prompt, request):
            if prompt == obligations.PROMPT:
                self.assertEqual(len(request["judgment"]), 5)
                return dict(order=3, deadline=5)
            return dict(matches=[dict(id=1, role="context"), dict(id=2, role="separate")])
        with patch.object(obligations.local_ai, "infer", side_effect=model), patch.object(ruling_ai, "infer") as old:
            self.assertTrue(layers.work(self.service))
            old.assert_not_called()
        return form, path

    def test_editor_changes_preserve_examples_and_confirmations(self):
        form, path = self.generate_duty()
        row = self.call("/opinions", cookie=self.person)["items"][0]
        original = Path.read_text

        def without_ui(path, *args, **kwargs):
            if path.suffix == ".js":
                self.fail("Legal checks must not read editor assets")
            return original(path, *args, **kwargs)

        with patch.object(Path, "read_text", without_ui):
            self.app = Application(self.service, public=True, legal=True)
            self.assertEqual(self.call("/opinions", cookie=self.person)["items"], [row])
            sent = self.call(path + "/respond", dict(version=row["version"], digest=row["proposal"],
                                                     answer="match", why=""), self.person)
            self.assertEqual(sent["comparison"], row["comparison"])
            self.assertEqual(sent["confirmation"]["answer"], "match")
            self.assertEqual(self.call("/opinions", cookie=self.person)["items"], [sent])
            self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"][0]["passage"], form["passage"])

    def test_pre_autosave_judgment_reopens_and_accepts_private_corrections(self):
        # Issue the original nested receipt, including the older section IDs.
        def original_receipt(kind, inputs):
            if kind == "provisions":
                kind = "provisions_before_autosave"
            return receipts.legacy(kind, inputs)

        with patch.object(receipts, "content", side_effect=original_receipt):
            form, path = self.generate_duty()
            original = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual([len(s["cases"]) for s in original["comparison"]["sections"]], [2, 6])
        phrase = "test passphrase for upgrade"
        self.call("/legal/lock", dict(action="setup", passphrase=phrase), self.person)
        self.service = Service(self.path, Backend(), queue=self.queue)
        self.service.section_ai = self.service.ruling_ai = True
        self.app = Application(self.service, public=True, legal=True)
        self.call("/opinions", cookie=self.person, status=423)
        self.assertEqual(self.call("/opinions", cookie=self.peer)["items"], [])
        self.call("/legal/lock", dict(action="unlock", passphrase=phrase), self.person)
        cookie = self.person + "; " + self.headers["Set-Cookie"].split(";")[0]
        row = self.call("/opinions", cookie=cookie)["items"][0]
        self.assertEqual(row, original)

        # An actual change to the legal outcome still invalidates the check.
        with patch.dict(layers.OPERATORS, separate="some false"):
            stale = self.call("/opinions", cookie=cookie)["items"][0]
            self.assertTrue(stale["stale"])
            self.assertNotIn("comparison", stale)
            self.call(path + "/respond", dict(version=row["version"], digest=row["proposal"],
                                              answer="match", why=""), cookie, status=409)

        with self.service.transaction() as db:
            payload = json.loads(db.execute("SELECT payload FROM opinions WHERE id=?", (row["id"],)).fetchone()[0])
        changed = dict(payload, passage="קטע שונה מפסק הדין")
        self.assertNotEqual(opinions.comparison(self.service, changed)["digest"], row["proposal"])

        row["relations"][1]["result"] = "חובה לפרסם נימוקים"
        change = dict(version=row["version"], relations=row["relations"])
        self.call(path + "/relations", change, cookie)
        self.assertTrue(layers.work(self.service))
        edited = self.call("/opinions", cookie=cookie)["items"][0]
        self.assertEqual(edited["id"], original["id"])
        self.assertEqual(edited["passage"], form["passage"])
        self.assertEqual(edited["relations"], change["relations"])
        self.assertNotEqual(edited["comparison"]["digest"], original["comparison"]["digest"])
        self.assertNotIn("confirmation", edited)
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"], [])

    def test_judgment_alone_generates_private_examples_and_keeps_deadline(self):
        form, path = self.generate_duty()
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertTrue(row["generatedRelations"])
        keep, duty = row["relations"]
        self.assertEqual(keep["effect"], "keep")
        self.assertEqual(duty["target"], "R3081404L199")
        self.assertIn("המלצת מועצת הבריאות", duty["condition"])
        self.assertIn("לנמק", duty["result"])
        self.assertIn("חודשיים מיום פסק הדין", duty["result"])
        self.assertNotIn("רשאי", duty["result"])
        self.assertEqual([len(s["cases"]) for s in row["comparison"]["sections"]], [2, 6])
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"], [])
        confirm = dict(version=row["version"], digest=row["comparison"]["digest"], answer="match", why="")
        sent = self.call(path + "/respond", confirm, self.person)
        self.assertTrue(self.call("/opinions/inbox", key=self.staff)["items"][0]["generatedRelations"])
        duty["result"] = "על השר לנמק"
        self.call(path + "/relations", dict(version=sent["version"], relations=[keep, duty]), self.person)
        self.assertTrue(layers.work(self.service))
        edited = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertNotIn("generatedRelations", edited)
        self.assertEqual(edited["opinion"], "")
        self.assertEqual(edited["passage"], form["passage"])
        self.assertEqual(edited["relations"][1]["result"], duty["result"])
        self.assertNotEqual(edited["comparison"]["digest"], confirm["digest"])
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"], [])

    def test_order_evidence_is_bounded_and_never_generated_prose(self):
        from intake import obligations
        item = dict(match="החזר עלות הנסיעה", role="separate", target="synthetic", source="pin", draft="pin")
        record = dict(case="Example", opinion="", passage="אם הוגשה בקשה להחזר עלות הנסיעה, על הרשות להשיב בכתב.",
                      scope=dict(items=[item], partial=False))
        valid = dict(order=1, deadline=0)
        for invalid in (None, {}, dict(valid, order=True), dict(valid, order=2), dict(valid, deadline=9),
                        dict(valid, deadline=1), dict(valid, result="invented")):
            self.assertFalse(obligations.propose(record, lambda *_: invalid))
        for text in ("לטענת העותר, אם הוגשה בקשה להחזר, על הרשות להשיב בכתב",
                     "אם הוגשה בקשה להחזר, הרשות רשאית להשיב בכתב",
                     "אם הוגשה בקשה למענק, על הרשות להשיב בכתב",
                     "אין אנו מורים לרשות לדון בהחזר", "אנו מורים לרשות לדון בהחזר. יש לבצע את הצו תוך שבוע"):
            self.assertFalse(obligations.propose(dict(record, passage=text), lambda *_: valid))
        self.assertFalse(obligations.propose(dict(record, opinion="לדעתי הנסיבות שונות"), lambda *_: valid))
        self.assertTrue(obligations.propose(record, lambda *_: valid))
        self.assertEqual(record["relations"][0]["result"], "על הרשות להשיב בכתב")
        self.assertEqual(record["relations"][0]["condition"], "הוגשה בקשה להחזר עלות הנסיעה")

    def test_correct_relationships_without_replacing_evidence(self):
        from intake import ruling_ai, provisions
        self.service.section_ai = self.service.ruling_ai = True
        form = dict(self.inferred("R3081404L548", "לפי סעיף 32(ב) על הקופה לשמור על איזון תקציבי."),
                    sharePassage=True, opinion="שר הבריאות ושר האוצר רשאים לדחות את המלצת מועצת הבריאות "
                    "לעדכון עלות סל שירותי הבריאות רק אם דנו בה לגופה ונימקו את החלטתם.")
        saved = self.call("/opinions", form, self.person, status=201)
        path = "/opinions/" + saved["id"]
        roles = dict(matches=[dict(id=1, role="context"), dict(id=2, role="separate"),
                              dict(id=99, role="direct")])
        with patch.object(provisions.local_ai, "infer", return_value=roles), patch.object(
                ruling_ai, "infer", return_value=dict(effect="require", sentence=2)):
            self.assertTrue(layers.work(self.service))
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual(row["clarification"], "target")
        self.assertNotIn("comparison", row)
        matches = row["scope"]["items"]
        self.assertEqual([(m["target"], m["clause"], m["origin"]) for m in matches],
                         [("R3081404L548", "(ב)", "passage"), ("R3081404L199", "(ב)(3)", "opinion")])
        changes = [dict(effect="keep", condition="", result="",
                        **{k: m[k] for k in ("target", "source", "draft")}) for m in matches]
        changes[1].update(effect="separate", condition="הוגשה ההמלצה", result="חובה לנמק את ההחלטה")
        data = dict(version=row["version"], relations=changes)
        route = path + "/relations"
        self.call(route, data, self.peer, status=404)
        self.call(route, dict(data, passage=""), self.person, status=400)
        self.call(route, dict(data, relations=changes[::-1]), self.person, status=400)
        for bad, code in [(dict(effect="bogus"), 400), (dict(result=""), 400), (dict(draft="old"), 409)]:
            self.call(route, dict(data, relations=[changes[0], dict(changes[1], **bad)]),
                      self.person, status=code)
        self.call(route, data, self.person)
        self.call(route, data, self.person, status=409)
        self.assertTrue(layers.work(self.service))
        section = "?section=" + matches[1]["target"]
        row = self.call("/opinions" + section, cookie=self.person)["items"][0]
        for field, value in form.items():
            self.assertEqual(row[field], value)
        model = row["comparison"]
        base, separate = model["sections"]
        self.assertEqual([c["result"] for c in base["cases"]], [True, False])
        self.assertEqual([c["result"] for c in separate["cases"]], [True, False, None]*2)
        self.assertNotIn(changes[1]["condition"], model["code"])
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"], [])
        confirm = dict(version=row["version"], answer="match", why="", digest=model["digest"])
        sent = self.call(path + "/respond", confirm, self.person)
        self.assertEqual(self.call("/opinions/inbox" + section, key=self.staff)["items"][0]["relations"], changes)
        self.call(path + "/verify", dict(version=sent["version"], digest=model["digest"]), key=self.staff)
        reviewed = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertTrue(reviewed["precedents"]["shared"])
        changes[1].update(effect="exclude", result="")
        updated = self.call(route, dict(data, version=reviewed["version"]), self.person)
        self.assertFalse(updated["precedents"]["shared"])
        self.assertNotIn("confirmation", updated)
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"], [])
        self.assertTrue(layers.work(self.service))
        latest = self.call("/opinions", cookie=self.person)["items"][0]
        self.call(path + "/respond", dict(confirm, version=latest["version"]), self.person, status=409)

    def test_uncited_background_does_not_distract_from_explicit_references(self):
        from intake import provisions
        form = self.inferred(text="סעיף 12 עוסק במשא ומתן.")
        items = [dict(target=str(i), sentence=1, cited=(i==1), score=42, heading="test", match="text", conclusion="draft") for i in range(4)]
        roles = ["context", "context", "context", "separate"]
        with patch.object(provisions, "shortlist", return_value=(items, False)):
            result = provisions.discover(self.service, form, generate=lambda *_: dict(
                matches=[dict(id=i, role=role) for i, role in enumerate(roles, 1)]))
        self.assertEqual([x["target"] for x in result["items"]], ["0", "1", "3"])

    def test_provision_matches_distinguish_named_laws_and_model_failure(self):
        from intake import provisions
        form = self.inferred("R3081404L548", "סעיף 9 לחוק המקרקעין. סעיף 32(ב).")
        self.assertEqual([x[1] for x in provisions.references("ראו סעיפים 9, 12 ו־32(ב).")], ["9", "12", "32"])
        result = provisions.discover(self.service, form, generate=lambda *_: {})
        self.assertTrue(result["partial"])
        self.assertEqual([(m["target"], m["role"]) for m in result["items"]],
                         [(form["target"], "possible"), (opinions.KEY, "possible")])


    def test_cited_opinion_stays_private_through_corrections(self):
        from intake import ruling_ai
        self.service.ruling_ai = True
        form = dict(self.inferred(), opinion="פיצויים ייפסקו רק אם נמסרה הודעה מראש.", passage="")
        saved = self.call("/opinions", form, self.person, status=201)
        path = "/opinions/" + saved["id"]

        def private(row):
            for query in ("", "?section=" + form["target"]):
                self.assertEqual(self.call("/opinions/inbox" + query, key=self.staff)["items"], [])
            for action in ("triage", "propose", "verify"):
                self.call(path + "/" + action, dict(version=row["version"], action="retain", feedback="x"),
                          key=self.staff, status=403)

        def generate():
            with patch.object(ruling_ai, "infer", return_value=dict(effect="require", sentence=1)):
                self.assertTrue(layers.work(self.service))
            row = self.call("/opinions", cookie=self.person)["items"][0]
            private(row)
            self.assertEqual(len(row["comparison"]["cases"]), 6)
            return dict(version=row["version"], digest=row["comparison"]["digest"], answer="match", why="")

        private(saved)
        first = generate()
        form.update(opinion="פיצויים ייפסקו רק אם הצד השני הסתמך על ההבטחה.")
        private(self.call(path, dict(form, version=first["version"]), self.person))
        corrected = generate()
        self.assertNotEqual(first["digest"], corrected["digest"])
        self.call(path + "/respond", first, self.person, status=409)
        self.call(path + "/respond", dict(corrected, digest=first["digest"]), self.person, status=409)
        sent = self.call(path + "/respond", corrected, self.person)
        inbox = self.call("/opinions/inbox", key=self.staff)["items"]
        self.assertEqual([x["opinion"] for x in inbox], [form["opinion"]])
        self.assertEqual(inbox[0]["case"], form["case"])
        reviewed = self.call(path + "/triage", dict(version=sent["version"], action="clarify", feedback="x"),
                             key=self.staff)
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"][0]["feedback"], "x")
        private(self.call(path, dict(form, version=reviewed["version"], opinion="האם זה נכון?"), self.person))
        with patch.object(ruling_ai, "infer", return_value=dict(effect="clarify")):
            self.assertTrue(layers.work(self.service))
        private(self.call("/opinions", cookie=self.person)["items"][0])

    def test_ruling_from_text_then_edit(self):
        from intake import ruling_ai
        form = self.inferred()
        self.call("/opinions", form, self.person, status=409)
        self.service.ruling_ai = True
        for bad in (dict(reference="javascript:alert(1)"), dict(passage=" "), dict(condition="extra"),
                    dict(interpretation={"effect": "require"}), dict(citation="")):
            self.call("/opinions", dict(form, **bad), self.person, status=400)
        self.call("/opinions", dict(form, draft="stale"), self.person, status=409)
        row = self.call("/opinions", form, self.person, status=201)
        self.assertEqual(row["state"], "checking")
        with patch.object(ruling_ai, "infer", return_value=dict(effect="require", sentence=1)):
            self.assertTrue(layers.work(self.service))
        first = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertNotIn("interpretation", first)
        model = first["comparison"]
        self.assertEqual(model["plan"]["conditions"], ["הצד השני הסתמך על ההבטחה"])
        self.assertEqual([c["result"] for c in model["cases"]], [True, False, None, False, False, False])
        self.assertNotIn("הצד השני", model["code"])
        self.assertEqual(self.call("/opinions", cookie=self.peer)["items"], [])
        response = dict(version=2, answer="match", digest=model["digest"], why="")
        path = "/opinions/" + row["id"]
        self.call(path+"/respond", response, self.peer, status=404)
        self.call(path+"/respond", response, self.person)
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"][0]["confirmation"]["answer"], "match")
        changed = dict(form, version=3, passage="", opinion="האם ניתן לפסוק פיצויים?")
        edited = self.call(path, changed, self.person)
        self.assertNotIn("confirmation", edited)
        with patch.object(ruling_ai, "infer", return_value=dict(effect="require", sentence=1)), \
                patch.object(layers, "lean") as prover:
            self.assertTrue(layers.work(self.service))
            prover.assert_not_called()
        revised = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual(revised["state"], "clarify")
        self.assertNotIn("comparison", revised)
        self.call(path+"/respond", dict(response, version=5), self.person, status=409)

    def test_ruling_operators_and_grounding(self):
        from intake import ruling_ai
        self.service.ruling_ai = True
        for key, passage, effect, results in (
            ("R3099043L44", "האיסור על הטעיה לא יחול אם הצרכן ידע על הטעות או אם העוסק תיקן אותה לפני העסקה.",
             "exclude", [True, False, None, False, None]),
            ("R3085755L48", "אם המשכיר התעלם מדרישה כתובה של השוכר, השוכר רשאי לתקן את הפגם בעצמו.",
             "separate", [True, False, None, True, False, None]),
            ("R2974734L50", "פיצויים ייפסקו רק אם נמסרה הודעה וגם הצד השני הסתמך עליה.",
             "require", [True, False, None, False, None])
        ):
            self.call("/opinions", self.inferred(key, passage), self.person, status=201)
            with patch.object(ruling_ai, "infer", return_value=dict(effect=effect, sentence=1)):
                self.assertTrue(layers.work(self.service))
            model = self.call("/opinions", cookie=self.person)["items"][0]["comparison"]
            self.assertEqual([c["result"] for c in model["cases"]][:len(results)], results)
            self.assertEqual(model["plan"]["effect"], effect)
        for raw in (dict(effect="exclude", sentence=1), dict(effect="require", sentence=2),
                    dict(effect="require", sentence=True), dict(effect="require", sentence=1, lean="sorry"),
                    dict(effect="clarify"), dict(effect="other")):
            self.call("/opinions", self.inferred(), self.person, status=201)
            with patch.object(ruling_ai, "infer", return_value=raw), patch.object(layers, "lean") as prover:
                self.assertTrue(layers.work(self.service))
                prover.assert_not_called()
            self.assertEqual(self.call("/opinions", cookie=self.person)["items"][0]["state"], "clarify")

    def test_ruling_definition_verified_against_original(self):
        from intake import ruling_ai
        self.service.ruling_ai = True
        text = "הסתרת מידע בזמן המשא ומתן אינה נחשבת להתנהגות בתום לב."
        form = self.inferred(text=text)
        self.call("/opinions", form, self.person, status=201)
        raw = dict(sentence=1, effect="setFalse", fact="actedInGoodFaith")
        with patch.object(ruling_ai, "infer", return_value=raw):
            self.assertTrue(layers.work(self.service))
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual([c["result"] for c in row["comparison"]["cases"]], [True, True, True, True, False, None])
        for wrong in ("damageCausedByNegotiation", "invented"):
            self.call("/opinions", form, self.person, status=201)
            with patch.object(ruling_ai, "infer", return_value=dict(raw, fact=wrong)):
                self.assertTrue(layers.work(self.service))
            self.assertEqual(self.call("/opinions", cookie=self.person)["items"][0]["state"], "clarify")
        self.call("/opinions", form, self.person, status=201)
        with patch.object(ruling_ai, "infer", return_value=raw), patch.object(layers, "lean", return_value=["failure"]):
            self.assertTrue(layers.work(self.service))
        failed = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual(failed["state"], "unchecked")
        self.assertNotIn("comparison", failed)

    def test_legacy_gantz_and_rolling_receipts_survive_editor_release(self):
        from intake import gantz, rolling, ruling_ai
        old = gantz.previous_digest(self.service)
        self.assertNotEqual(old, self.service.gantz["digest"])
        # An existing Gantz proposal is still bound to its original version.
        form = dict(self.form, track="judgment", position="separate", pins=["Barak 27"])
        with patch.dict(self.service.gantz, digest=old):
            saved = self.call("/opinions", form, self.person, status=201)
        self.assertEqual(self.call("/opinions", cookie=self.person)["items"], [saved])
        self.service.ruling_ai = True
        parent = rolling.digest([old, rolling.PARENT, rolling.REMEDY, rolling.template()])
        form = dict(self.inferred(opinions.KEY), parent=parent, **rolling.EXAMPLE)
        self.call("/opinions", form, self.person, status=201)
        with (patch.dict(self.service.gantz, digest=old),
              patch.object(receipts, "content", side_effect=receipts.legacy),
              patch.object(ruling_ai, "infer", return_value=dict(effect="exclude", sentence=1))):
            self.assertTrue(layers.work(self.service))
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual(row["parent"], parent)
        response = dict(version=row["version"], answer="match", digest=row["comparison"]["digest"], why="")
        sent = self.call("/opinions/" + row["id"] + "/respond", response, self.person)
        self.assertEqual(sent["confirmation"]["answer"], "match")
        with patch.dict(self.service.gantz, digest="changed"):
            self.assertTrue(all(r["stale"] for r in self.call("/opinions", cookie=self.person)["items"]))

    def test_rolling_remedy_and_stale_parent(self):
        from intake import ruling_ai
        self.service.ruling_ai = True
        chain = self.call("/legal/context")["chain"]
        form = dict(self.inferred(chain["target"]), parent=chain["parent"], **chain["example"])
        self.call("/opinions", dict(form, parent="obsolete"), self.person, status=409)
        self.call("/opinions", dict(form, date="2014-02-27"), self.person, status=400)
        self.call("/opinions", dict(self.inferred(), parent=form["parent"]), self.person, status=409)
        row = self.call("/opinions", form, self.person, status=201)
        with patch.object(ruling_ai, "infer", return_value=dict(effect="exclude", sentence=1)):
            self.assertTrue(layers.work(self.service))
        first = self.call("/opinions", cookie=self.person)["items"][0]
        model = first["comparison"]
        self.assertEqual(model["plan"]["logic"], "all")
        self.assertEqual(len(model["plan"]["conditions"]), 2)
        self.assertEqual([c["result"] for c in model["cases"]],
                         ["notEstablished", "needsFinding", "needsFinding", "barSupported",
                          "needsFinding", "needsFinding", "notEstablished", "needsFinding"])
        self.assertIn("preservesStatute", model["code"])
        self.assertIn("outsideSlice", model["code"])
        self.assertNotIn("הרוכש", model["code"])
        path = "/opinions/" + row["id"] + "/respond"
        response = dict(version=first["version"], answer="match", digest=model["digest"], why="")
        original = self.service.gantz
        self.service.gantz = dict(original, digest="superseded")
        self.call(path, response, self.person, status=409)
        self.assertTrue(self.call("/opinions", cookie=self.person)["items"][0]["stale"])
        self.service.gantz = original
        self.call(path, response, self.person)
        self.assertEqual(self.call("/opinions/inbox", key=self.staff)["items"][0]["confirmation"]["answer"], "match")
        self.service.gantz = None
        stale = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertTrue(stale["stale"])
        self.assertNotIn("confirmation", stale)

    def test_different_ruling_on_remedy(self):
        from intake import ruling_ai
        self.service.ruling_ai = True
        chain = self.call("/legal/context")["chain"]
        form = dict(self.inferred(chain["target"], "לדעתי שלילת אכיפה לפי הלכת גנז אפשרית רק אם הרוכש השני פעל בתום לב אובייקטיבי."),
                    parent=chain["parent"])
        self.call("/opinions", form, self.person, status=201)
        with patch.object(ruling_ai, "infer", return_value=dict(effect="require", sentence=1)):
            self.assertTrue(layers.work(self.service))
        model = self.call("/opinions", cookie=self.person)["items"][0]["comparison"]
        self.assertEqual([c["result"] for c in model["cases"]],
                         ["barSupported", "notEstablished", "needsFinding", "notEstablished", "needsFinding"])


    def test_cross_contributor_court_sources_are_opt_in_and_reviewed(self):
        from intake import ruling_ai, precedents
        self.service.ruling_ai = True
        first = dict(self.inferred(), case="ע״א 1212/15", date="2015-01-01",
                     opinion="פרטי ולא לשיתוף", sharePassage=True)
        later = dict(self.inferred(text="בהמשך לע״א 1212/15 הזכות לפיצויים חלה גם על מעסיק זמני."),
                     case="ע״א 9999/23")
        first_row = self.call("/opinions", first, self.person, status=201)
        path = "/opinions/" + first_row["id"]
        with patch.object(ruling_ai, "infer", return_value=dict(effect="require", sentence=1)):
            self.assertTrue(layers.work(self.service))
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual(row["precedents"]["count"], 0)
        digest = row["comparison"]["digest"]
        self.call(path+"/verify", dict(version=2, digest=digest), key=self.staff, status=403)
        self.call(path+"/respond", dict(version=2, answer="match", digest=digest, why=""), self.person)
        self.call(path+"/verify", dict(version=3, digest=digest), self.peer, status=403)
        new = self.call("/opinions", later, self.peer, status=201)
        with self.service.transaction() as db:
            self.assertFalse(precedents.candidates(db, new["id"], later))
        accepted = self.call(path+"/verify", dict(version=3, digest=digest), key=self.staff)
        self.assertTrue(accepted["precedents"]["shared"])
        with patch.object(precedents.local_ai, "infer", return_value={"links":[dict(id=1, relation="builds_on")]}), \
                patch.object(ruling_ai, "infer", return_value=dict(effect="clarify")):
            self.assertTrue(layers.work(self.service))
        review = self.call("/opinions", cookie=self.peer)["items"][0]
        self.assertEqual(review["precedents"]["links"][0]["relation"], "builds_on")
        self.assertEqual(review["precedents"]["links"][0]["summary"], first["passage"])
        self.assertNotIn(first["opinion"], json.dumps(review, ensure_ascii=False))
        self.assertTrue(review["comparison"]["linksOnly"])
        reply = dict(version=2, digest=review["comparison"]["digest"], answer="match", why="")
        self.call(path+"/withdraw", dict(version=4), self.person)
        self.call("/opinions/"+new["id"]+"/respond", reply, self.peer, status=409)
        stale = self.call("/opinions", cookie=self.peer)["items"][0]
        self.assertTrue(stale["stale"])
        self.assertNotIn("precedents", stale)

    def test_general_limit_and_statute_separation(self):
        from intake import ruling_ai, precedents
        self.service.ruling_ai = True
        old = dict(self.inferred(), case="ע״א 1212/15", date="2015-02-01")
        later = dict(self.inferred(text="ההלכה בע״א 1212/15 בדבר פיצויים לא תחול אם הצד השני הסתיר מידע מהותי."),
                     case="ע״א 5555/23")
        baseline = self.call("/legal/sections?key="+old["target"])
        self.call("/opinions", self.form, self.person, status=201)
        self.call("/opinions", old, self.person, status=201)
        with patch.object(ruling_ai, "infer", return_value=dict(effect="require", sentence=1)):
            self.assertTrue(layers.work(self.service))
        def submit_prior():
            prior = self.call("/opinions", cookie=self.person)["items"][0]
            self.call("/opinions/" + prior["id"] + "/respond",
                      dict(version=prior["version"], digest=prior["comparison"]["digest"], answer="match", why=""),
                      self.person)

        submit_prior()
        self.call("/opinions", later, self.person, status=201)
        with patch.object(precedents.local_ai, "infer", return_value={"links":[dict(id=1, relation="limits")]}), \
                patch.object(ruling_ai, "infer", return_value=dict(effect="exclude", sentence=1)):
            self.assertTrue(layers.work(self.service))
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual(row["precedents"]["links"][0]["relation"], "limits")
        model = row["comparison"]
        self.assertIn("earlierGround", model["code"])
        self.assertNotIn("1212/15", model["code"])
        self.assertEqual([c["result"] for c in model["cases"]], [False,True,None,False,False,False])
        self.assertTrue(all(c["statutory"] for c in model["cases"]))
        self.assertEqual(self.call("/legal/sections?key="+old["target"]), baseline)
        with self.service.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM statutory_reviews").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM court_decisions").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT relation FROM court_treatments").fetchall(), [("limits",)])
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertFalse(db.execute("SELECT 1 FROM jobs").fetchone())
        response = dict(version=2, digest=model["digest"], answer="match", why="")
        self.call("/opinions/"+row["id"]+"/respond", response, self.person)
        # An earlier private draft cannot leak through another receipt or invalidate it.
        self.call("/opinions", dict(old, case="ע״א 4545/16", date="2016-02-01"), self.person, status=201)
        with patch.object(ruling_ai, "infer", return_value=dict(effect="require", sentence=1)):
            self.assertTrue(layers.work(self.service))
        receipt = self.call("/opinions/inbox", key=self.staff)["items"][0]
        self.assertEqual(receipt["id"], row["id"])
        self.assertEqual(receipt["precedents"]["count"], 1)
        self.assertNotIn("4545/16", json.dumps(receipt, ensure_ascii=False))
        submit_prior()
        stale = self.call("/opinions", cookie=self.person)["items"][1]
        self.assertTrue(stale["stale"])
        self.assertNotIn("confirmation", stale)

    def test_grounding_chronology_and_authority(self):
        from intake import precedents
        self.service.ruling_ai = True
        form = dict(self.inferred(opinions.KEY, "אנו מבטלים את ההלכה שנקבעה בע״א 2643/97."),
                    court="בית המשפט העליון", date="2020-11-16")
        row = self.call("/opinions", form, self.person, status=201)
        with self.service.transaction() as db:
            pool = precedents.candidates(db, row["id"], form)
        self.assertEqual(set(p["date"] for p in pool.values()), {"2014-02-27","2003-02-05"})
        key = next(k for k in pool if "2643" in pool[k]["case"])
        i = list(pool).index(key)+1
        raw = {"links":[dict(id=i, relation="overturns", sentence=1)]}
        with patch.object(precedents.local_ai, "infer", return_value=raw):
            for change in [dict(court="Other"), dict(passage="", opinion=form["passage"]),
                           dict(passage="איננו מבטלים את ההלכה שנקבעה בע״א 2643/97."),
                           dict(passage="אנו דוחים את הערעור על פסק הדין בע״א 2643/97.")]:
                self.assertEqual(precedents.discover(pool, dict(form, **change))["links"][key][0], "uncertain")
            with patch.object(layers, "lean") as prover:
                self.assertTrue(layers.work(self.service))
                prover.assert_not_called()
        row = self.call("/opinions", cookie=self.person)["items"][0]
        self.assertEqual(row["precedents"]["links"][0]["relation"], "overturns")
        self.assertTrue(row["comparison"]["linksOnly"])
        with patch.object(precedents.local_ai, "infer", return_value={"links":[dict(id=700, relation="limits")]}):
            result = precedents.discover(pool, dict(form, passage="אין כאן הכרעה מתאימה."))
            self.assertTrue(result["partial"])
            self.assertFalse(result["links"])
