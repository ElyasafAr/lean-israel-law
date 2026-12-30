"""End-to-end generic court layering over an unrelated real statutory draft."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import contribute
from intake import auto_chain, auto_read, auto_review, automatic, discovery, layers, ruling_ai
from intake.service import Service, Preview, Error


class AutoReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queue = contribute.inventory()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name)
        self.service = Service(path/"local.db", Preview(), queue=self.queue)
        auto_review.setup(self.service)
        self.service.discovery_index = path/"archive.db"
        self.db = discovery.connect(self.service.discovery_index)
        self.addCleanup(self.db.close)
        self.key = "R2933946L11"
        info,_ = layers.read(self.service,self.key)
        self.owner = self.service.invite()[0]
        self.peer = self.service.invite()[0]
        for n in range(3):
            stamp = "2020-02-0"+str(n+1)
            doc = "publication:"+str(n)
            self.db.execute("INSERT INTO documents VALUES(?,?,?,?,?,?,?,?)",
                            (doc,"publication","דוגמה",json.dumps(["בדיקה "+str(n)]),stamp,stamp,str(n),"judgment"))
            self.db.execute("INSERT INTO hits VALUES(?,?,?,?,?,?,NULL)",
                            (doc,self.key,info["source"],0,"במקרה שלפנינו תקום הזכאות רק אם הפריטים מאותו סוג.", "[]"))
        self.db.commit()

    def seed(self):
        def generate(prompt,data):
            if prompt==discovery.PROMPT:
                return dict(role="interprets")
            return dict(effect="require",sentence=1)
        with redirect_stdout(io.StringIO()):
            discovery.analyze(self.db,self.key,self.queue,3,generate=generate)
            automatic.screen(self.db,self.queue,self.key,generate)
        return self.view()

    def view(self,owner=None,data=None):
        return auto_review.route(self.service,owner or self.owner,self.key,"",data)

    def submit(self,view,n,answer,note=""):
        return self.view(data=dict(digest=view["digest"],version=view["version"],
                                   id=view["items"][n]["id"],answer=answer,note=note))

    def test_existing_discovery_plan_and_response_survive_receipt_upgrade(self):
        old = Path(automatic.__file__).parent / "receipt_v1"
        sources = [(old / (name + ".txt")).read_text() for name in ("automatic", "ruling_ai")]
        with patch.object(automatic.receipts, "discovery_sources", return_value=sources):
            confirmed = self.submit(self.seed(), 0, "agree")
        self.assertEqual(self.view(), confirmed)
        self.assertEqual(automatic.receipts.discovery_sources("new", "engine"), ("new", "engine"))

    def test_replay(self):
        first = self.seed()
        self.assertEqual(first["items"][1]["current"]["repeat"],0)
        confirmed = self.submit(first,2,"agree")
        with self.assertRaises(Error):
            self.submit(first,0,"agree")
        checking = self.submit(confirmed,0,"revise","הזכאות לא תחול אם הפריטים נמכרים בנפרד.")
        self.assertEqual(checking["status"],"checking")
        auto_review.work(self.service,lambda *_:dict(sentence=1,effect="exclude",condition="ignored"))
        updated = self.view()
        self.assertEqual(updated["replay"],dict(start=0,count=2))
        self.assertNotEqual(first["program"],updated["program"])
        self.assertTrue(updated["items"][2]["review"]["stale"])
        self.assertEqual(updated["items"][1]["current"]["effect"],"require")
        self.assertEqual(updated["items"][0]["current"]["condition"],"הפריטים נמכרים בנפרד")
        self.assertGreater(updated["checks"],first["checks"])
        self.assertEqual(self.view(self.peer),first)
        self.submit(updated,0,"withdraw")
        auto_review.work(self.service)
        self.assertEqual(self.view()["program"],first["program"])
        with self.service.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM jobs").fetchone()[0],0)

    def test_ambiguous_and_failure(self):
        first = self.seed()
        self.submit(first,0,"revise","האם יש לשנות את התנאי?")
        auto_review.work(self.service,lambda *_:self.fail())
        unclear = self.view()
        self.assertEqual(unclear["status"],"clarify")
        self.assertEqual(unclear["program"],first["program"])
        self.submit(unclear,0,"revise","הזכאות לא תחול אם הפריטים נמכרים בנפרד.")
        with patch.object(auto_chain,"lean",return_value=["failed"]),self.assertLogs(level="WARNING"):
            auto_review.work(self.service,lambda *_:dict(sentence=1,effect="exclude"))
        self.assertEqual(self.view()["status"],"failed")
        self.assertEqual(self.view()["program"],first["program"])

    def test_source_change_blocks_stale_replay(self):
        first = self.seed()
        self.submit(first,0,"revise","ללא שינוי")
        with self.db:
            discovery.ingest(self.db,[dict(id="publication:1",remove=True)],{})
        with self.assertRaises(Error):
            self.view()
        with self.assertLogs(level="WARNING"):
            auto_review.work(self.service)
        self.assertEqual(self.db.execute("SELECT count(*) FROM auto_plans").fetchone()[0],2)

    def test_evidence_boundary(self):
        passages = [dict(text="במקרה זה תקום הזכאות רק אם הספק הודיע מראש.",offset=5)]
        for raw in [dict(effect="exclude",sentence=1),dict(effect="require",sentence=9),
                    dict(effect="require",sentence=1,condition="arbitrary"),{},None]:
            self.assertEqual(auto_read.interpret({},passages,lambda *_:raw)["effect"],"unclear")
        self.assertEqual(auto_read.interpret({},passages,lambda *_:dict(effect="require",sentence=1))
                         ["condition"],"הספק הודיע מראש")
        with self.assertRaises(ruling_ai.Clarify):
            auto_read.correct({},{},"הזכאות לא תחול אם החוזה בוטל.",
                              lambda *_:dict(effect="require",sentence=1))
