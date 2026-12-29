"""No archive, networking, accounts or model weights required."""
import json
from pathlib import Path
import tempfile
import unittest

from intake import discovery as d


class TestDiscovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"index.sqlite"
        self.db = d.connect(self.path)
        self.addCleanup(self.db.close)
        self.key = "R2962156L47"
        self.index = {"9":{"חוק המקרקעין":[(self.key,"pin")]}}
        self.item = dict(id="test",status="published",kind="judgment",case="ע״א 511/21",court="דוגמה",
                         date="2021-03-15",text='סעיף 9 לחוק המקרקעין הוזכר בע״א 2643/97.')

    def apply(self, *entries):
        src = self.path.parent/"input.jsonl"
        src.write_text("".join(json.dumps(x)+"\n" for x in entries))
        with self.db:
            d.ingest(self.db, d.publications(src), self.index)

    def read(self):
        return d.browse(self.path,self.key,"pin",'ע"א 2643/97',0)

    def test_corrected_retracted_and_replayed(self):
        self.apply(self.item,self.item)
        self.assertEqual(self.read()["matches"],1)
        self.assertFalse(list(d.records(self.db,self.key,"old pin")))
        correction = dict(self.item, text="החלפה לפי סעיף 9 לחוק המקרקעין.")
        self.apply(correction)
        self.assertEqual(self.read()["matches"],0)
        self.assertEqual(self.read()["total"],1)
        self.apply(dict(id="test", status="withdrawn"), self.item)
        self.assertEqual(self.read()["total"],0)
        for table in ("documents","citations","hits","later_mentions"):
            self.assertEqual(self.db.execute("SELECT count(*) FROM "+table).fetchone()[0],0)

    def test_only_cleared_publications(self):
        for change in (dict(status="private"),dict(DocumentID="sensitive"),dict(kind="pleading")):
            with self.assertRaises(ValueError):
                self.apply(self.item,dict(self.item,**change))
        self.assertEqual(self.read()["total"],0)

    def test_later_reference_and_reported_position(self):
        self.apply(dict(self.item, text="בהתאם לכך החיל בית המשפט את הלכת ע״א 2643/97 לפי סעיף 9 לחוק המקרקעין. "
                        + "א "*340+"על פי הלכת גנז נדרשת בדיקה נוספת."))
        row, = list(d.records(self.db,self.key,"pin"))
        self.assertIn("הלכת גנז",row["references"][0]["later"]["excerpt"])
        def model(prompt,data):
            if "earlier" in data:
                return {"links":[{"id":1,"relation":"builds_on","sentence":1}]}
            return {"role":"applies"}
        ai = d.assess(row,dict(title="דוגמה",label="9"),model)
        with self.db:
            self.db.execute("UPDATE hits SET ai=?", (json.dumps(ai),))
        self.assertEqual(self.read()["items"][0]["analysis"]["links"][0]["relation"],"reported")
        self.assertIsNone(d.assess(row,dict(title="דוגמה",label="9"),lambda *_:dict(role="confirmed")))

    def test_no_partial_number_or_ambiguous_section(self):
        self.assertFalse(list(d.matches("סעיף 90 לחוק המקרקעין",self.index)))
        self.assertEqual(list(d.matches("סעיף 9(א) לחוק המקרקעין",self.index)),[(self.key,"pin",0)])
        self.index["9"]["חוק המקרקעין"].append(("duplicate","pin2"))
        self.assertFalse(list(d.matches(self.item["text"],self.index)))
        self.assertEqual(d.citation('רע״א 2643/97'),'רע"א 2643/97')


    def test_right_and_precedent_are_distinct(self):
        self.assertEqual(d.treatment("limits","יש לסייג את זכותו של הקונה לפי הלכת פלוני"),"uncertain")
        self.assertEqual(d.treatment("limits","הלכת פלוני אינה חלה כאן"),"limits")
        self.assertEqual(d.treatment("applies","לטענת המערער זכויותיו גוברות לפי הלכת פלוני"),"reported")
        self.assertEqual(d.treatment("applies","לסקירה ראו הלכת פלוני"),"uncertain")
