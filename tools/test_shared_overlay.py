"""Promotion, disagreement, source binding and confidentiality over a real draft."""
import json
import unittest
from unittest.mock import patch

from intake import auto_chain, auto_review, opinions, shared_overlay as overlay
from intake.service import Error
import test_auto_review


class TestSharedOverlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_auto_review.AutoReview.setUpClass()

    def setUp(self):
        self.fx = test_auto_review.AutoReview()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.s = self.fx.service
        self.a,self.b = self.fx.owner,self.fx.peer
        self.reviewer = opinions.invite(self.s)[0]
        self.first = self.fx.seed()
        self.digest = self.first["digest"]
        self.item = self.first["items"][0]["id"]

    def call(self,who,action=None,staff=False,revision=0,key=None,**kw):
        data = None if not action else dict(action=action,id=key or self.item,
                                           digest=self.digest,revision=revision,**kw)
        return overlay.route(self.s,who,self.fx.key,"",data,staff)

    def private(self,who,answer,note="",n=0):
        view = self.fx.view(who)
        data = dict(id=view["items"][n]["id"],version=view["version"],digest=self.digest,
                    answer=answer,note=note)
        return self.fx.view(who,data)

    def prepare(self,who,correction=False,revision=0,n=0):
        key = self.first["items"][n]["id"]
        if correction:
            self.private(who,"revise","הזכאות לא תחול אם הפריטים נמכרים בנפרד.",n)
            auto_review.work(self.s,lambda *_:dict(sentence=1,effect="exclude"))
        version = self.private(who,"agree","DO NOT SHARE MY NOTES",n)["version"]
        preview = self.call(who,"preview",key=key,revision=revision,version=version)
        return dict(key=key,version=version,receipt=preview["preview"]["receipt"],
                    consent=True,pinpoint="Example ¶5",revision=revision)

    def panel(self,who=None):
        return self.call(who or self.reviewer,staff=True)["items"][0]

    def decide(self,row,selected=None,revision=0,who=None):
        return self.call(who or self.reviewer,"resolve",staff=True,revision=revision,
                         ballot=row["ballot"],selected=selected,reason="Illustrative rationale ¶5")

    def test_dispute(self):
        a = self.prepare(self.a,True)
        self.call(self.a,"submit",**a)
        stale = self.panel()
        old = stale["proposals"][0]["id"]
        self.call(self.b,"submit",**self.prepare(self.b))
        observer = self.s.invite()[0]
        view = self.call(observer)
        self.assertEqual(view["revision"],0)
        self.assertIsNone(view["run"])
        self.assertTrue(view["items"][0]["disputed"])
        self.assertEqual(view["items"][0]["proposals"],[])
        panel = self.panel()
        self.assertEqual(len(panel["proposals"]),2)
        self.assertNotIn("DO NOT SHARE",json.dumps(panel))
        self.assertNotIn("quote",panel["proposals"][0]["plan"])
        with self.assertRaises(Error):
            self.decide(stale,old)
        with patch.object(auto_chain,"lean",return_value=["disagreement"]):
            with self.assertRaises(Error):
                self.decide(panel,old)
        self.assertEqual(self.call(observer)["revision"],0)
        self.decide(panel,old)
        after = self.call(observer)
        self.assertEqual(after["revision"],1)
        self.assertEqual([p["effect"] for p in after["plans"]],["exclude","keep","keep"])
        self.assertEqual(after["run"]["frames"][-1][2]["after"][0],False)
        self.assertEqual(self.call(self.b)["items"][0]["mine"],"alternative")
        self.assertEqual(len(self.panel()["past"]),2)
        self.assertNotIn("DO NOT SHARE",json.dumps(after))
        self.assertEqual(self.fx.view(self.b)["items"][0]["current"]["effect"],"require")
        self.call(self.b,"submit",**self.prepare(self.b,revision=1))
        dispute = self.panel()
        self.assertTrue(dispute["disputed"])
        self.decide(dispute,revision=1)
        self.assertEqual(self.call(observer)["revision"],1)
        self.assertEqual(len(self.panel()["history"]),2)
        with self.s.transaction() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],0)

    def test_consent_and_auth(self):
        with self.assertRaises(Error):
            self.call(self.a,"preview",version=0)
        data = self.prepare(self.a)
        for change in [dict(consent=False),dict(receipt="invalid"),dict(pinpoint="  "),dict(note="private")]:
            with self.assertRaises(Error):
                self.call(self.a,"submit",**{**data,**change})
        self.call(self.a,"submit",**data)
        with self.assertRaises(Error):
            self.call(self.b,staff=True)
        pid = self.panel()["proposals"][0]["id"]
        with self.assertRaises(Error):
            self.call(self.b,"retract",proposal=pid)
        self.call(self.a,"retract",proposal=pid)
        self.assertEqual(self.panel()["count"],0)
        self.call(self.reviewer,"submit",**self.prepare(self.reviewer))
        panel = self.panel()
        self.assertFalse(panel["eligible"])
        with self.assertRaises(Error):
            self.decide(panel,panel["proposals"][0]["id"])

    def test_repeat_and_invalidation(self):
        for person in [self.a,self.b]:
            self.call(person,"submit",**self.prepare(person))
        self.assertFalse(self.panel()["disputed"])
        self.private(self.a,"withdraw")
        self.assertEqual(self.panel()["count"],1)
        self.call(self.a,"submit",**self.prepare(self.a,n=2))
        row = self.panel()
        self.decide(row,row["proposals"][0]["id"])
        self.assertEqual(self.call(self.a)["items"][2]["mine"],"outdated")
        with self.assertRaises(Error):
            self.decide(row,row["proposals"][0]["id"])
