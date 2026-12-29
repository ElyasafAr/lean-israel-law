"""The hosted workspace runs without a discovery index or model weights."""
import unittest
import test_legal_opinions
from intake import hosted, auto_review


class HostedLawyers(unittest.TestCase):
    def test_section_picker_groups_legislation_and_keeps_the_selected_source(self):
        from urllib.parse import urlencode
        t = test_legal_opinions.TestOpinions()
        t.setUpClass()
        t.setUp()
        self.addCleanup(t.doCleanups)

        def search(**params):
            return t.call("/legal/sections?" + urlencode(params))

        laws = search(q="חוק ביטוח לאומי")["laws"]
        self.assertTrue(laws[0]["title"].startswith("חוק הביטוח הלאומי"))
        self.assertEqual(laws[0]["match"], "title")
        children = next(group for group in laws if "(ילד נכה)" in group["title"])
        self.assertEqual(children["match"], "related")
        sections = search(law=children["key"])
        self.assertEqual([group["title"] for group in sections["laws"]], [children["title"]])
        self.assertEqual(sections["total"], children["count"])
        self.assertEqual(sections["items"][0]["key"], "R2931572L9")
        self.assertEqual(search(law=children["key"], section="תקנה 2א")["items"][0]["key"],
                         "R2931572L57")
        selected = search(key="R2931572L9")
        self.assertEqual(selected["heading"], "1. הגדרות")
        self.assertEqual(selected["title"], children["title"])
        self.assertTrue(selected["excerpt"][0].startswith(selected["quote"]))
        self.assertEqual(len(selected["excerpt"]), 6)
        self.assertEqual(search(q="R2974734L50")["items"][0]["key"], "R2974734L50")
        t.call("/legal/sections?law=unknown", status=404)

    def test_one_time_reviewer(self):
        from pathlib import Path
        import tempfile
        import sqlite3
        from intake import opinions
        from intake.service import Service, Preview, token_hash, Error
        with tempfile.TemporaryDirectory() as tmp:
            service = Service(Path(tmp)/"test.db", Preview(), queue={})
            opinions.setup(service)
            _, guest = service.invite()
            with self.assertRaises(sqlite3.IntegrityError):
                opinions.first_reviewer(service, token_hash(guest))
            opinions.first_reviewer(service, token_hash("first"))
            owner = service.auth("first")[0]
            with service.transaction() as db:
                self.assertEqual(db.execute("SELECT owner FROM opinion_staff").fetchall(), [(owner,)])
            service.rotate(owner, revoke=True)
            for key in ("first", "different"):
                opinions.first_reviewer(service, token_hash(key))
                with self.assertRaises(Error):
                    service.auth(key)

    def test_section_opinion_is_private_until_confirmed(self):
        from unittest.mock import patch
        from intake import layers
        t = test_legal_opinions.TestOpinions()
        t.setUpClass()
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.service.section_ai = t.service.ruling_ai = True
        inbox = lambda: t.call("/opinions/inbox", key=t.staff)["items"]
        cases = (
            ("R2974734L50", "פיצויים בשל חוסר תום לב במשא ומתן ייפסקו רק אם נמסרה הודעה מראש", "require"),
            ("R2971156L66", "מגבלת שלושים הימים לא תחול אם הבקשה למידע הוגשה בעילום שם", "exclude"),
        )
        for key, text, effect in cases:
            info = t.call("/legal/sections?key=" + key)
            data = dict(track="opinion", target=key, draft=info["draft"], language="he",
                        source=info["source"], opinion=text)
            t.call("/opinions", dict(data, opinion=""), t.person, status=400)
            t.call("/opinions", dict(data, draft="changed"), t.person, status=409)
            saved = t.call("/opinions", data, t.person, status=201)
            path = "/opinions/" + saved["id"]
            self.assertEqual(inbox(), [])
            with patch("intake.ruling_ai.infer", return_value=dict(sentence=1, effect=effect)):
                self.assertTrue(layers.work(t.service))
            row = t.call("/opinions", cookie=t.person)["items"][0]
            self.assertEqual(row["state"], "model_review")
            model = row["comparison"]
            self.assertEqual(model["plan"]["effect"], effect)
            self.assertIn("Draft." + key + ".supports", model["code"])
            self.assertNotIn(text, model["code"])
            self.assertEqual(len(model["cases"]), 6)
            self.assertEqual([x["result"] for x in model["cases"][:3]],
                             [True, False, None] if effect == "require" else [False, True, None])
            self.assertEqual(inbox(), [])
            self.assertEqual(t.call("/opinions", cookie=t.peer)["items"], [])
            with t.service.transaction() as db:
                self.assertIsNone(db.execute("SELECT 1 FROM court_decisions WHERE submission=?",
                                             (saved["id"],)).fetchone())
            t.call(path + "/triage", dict(action="retain", version=row["version"], feedback="x"),
                   key=t.staff, status=403)
            response = dict(version=row["version"], digest=model["digest"], answer="match", why="")
            t.call(path + "/respond", dict(response, digest="stale"), t.person, status=409)
            confirmed = t.call(path + "/respond", response, t.person)
            self.assertEqual(inbox()[0]["id"], row["id"])
            revised = t.call(path, dict(data, version=confirmed["version"], opinion="האם זה נכון?"), t.person)
            self.assertNotIn("confirmation", revised)
            self.assertEqual(inbox(), [])
            with patch("intake.ruling_ai.infer", return_value=dict(effect="clarify")):
                layers.work(t.service)
            revised = t.call("/opinions", cookie=t.person)["items"][0]
            self.assertEqual(revised["state"], "clarify")
            self.assertNotIn("comparison", revised)
            t.call(path + "/withdraw", dict(version=revised["version"]), t.person)


    def test_guest_flow(self):
        t = test_legal_opinions.TestOpinions()
        t.setUpClass()
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.service.hosted_series = hosted.prepare(t.service)
        auto_review.setup(t.service)
        params = "?section=R2962156L47&cites=%D7%A2%22%D7%90%202643%2F97"
        path = "/opinions/overlay"
        first = t.call(path+params)
        self.assertEqual(len(first["items"]),10)
        self.assertTrue(first["hosted"])
        item = first["items"][1]
        payload = dict(digest=first["digest"],version=0,id=item["id"],answer="revise",note="",
                       change=dict(effect="exclude",condition="הרוכש השני ידע לפני החתימה",result=""))
        t.call(path+params,payload,status=401)
        t.call(path+params,payload,t.person)
        auto_review.work(t.service)
        changed = t.call(path+params,cookie=t.person)
        self.assertEqual(changed["replay"]["count"],8)
        self.assertEqual(t.call(path+params,cookie=t.peer),first)
        self.assertEqual(t.call(path+params),first)
        t.call(path+"/panel"+params,cookie=t.person,status=403)
        self.assertEqual(t.call(path+"/panel"+params,key=t.staff)["revision"],0)
        t.call(path+params,dict(payload,version=2,answer="revise",change={}),t.person,status=400)
        t.call("/legal/discovery"+params,status=404)
