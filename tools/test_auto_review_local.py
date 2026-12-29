"""Optional real-model replay. Uses a temporary opinion DB and a read-only local discovery snapshot."""
import os
from pathlib import Path
import tempfile
import unittest

from intake import ROOT, auto_chain, auto_review, auto_read, automatic, discovery, opinions, rolling
from intake.service import Service, Preview


@unittest.skipUnless(os.environ.get("OVERLAY_TEST_LOCAL")=="1","Requires the local screened archive and MLX")
class GantzReplay(unittest.TestCase):
    def test_ten(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        service = Service(Path(tmp.name)/"opinions.db",Preview())
        service.discovery_index = discovery.DEFAULT
        auto_review.setup(service)
        owner,_ = service.invite()
        args = service,owner,opinions.KEY,auto_read.GANTZ
        first = view = auto_review.route(*args)
        self.assertEqual(len(view["items"]),10)
        sample = [
            ("3180/05","לדעתי ההגנה לא תחול אם השני בזמן ידע על העסקה הראשונה בזמן.","exclude"),
            ("1117/06","יש לשלול אכיפה רק אם הרוכש השני ערך בירור סביר במרשם.","require"),
            ("580/10","אם העירייה הציגה מצג של ויתור והקונים הסתמכו עליו לרעתם, יש לבחון השתק נגד העירייה.","separate"),
        ]
        for docket,note,effect in sample:
            index = next(n for n,r in enumerate(view["items"]) if r["case"].endswith(docket))
            data = dict(digest=view["digest"],version=view["version"],answer="revise",
                        id=view["items"][index]["id"],note=note)
            self.assertEqual(auto_review.route(*args,data)["status"],"checking")
            self.assertTrue(auto_review.work(service))
            new = auto_review.route(*args)
            self.assertEqual(new["status"],"ready")
            self.assertEqual(new["items"][:index],view["items"][:index])
            self.assertEqual(new["items"][index]["current"]["effect"],effect)
            self.assertEqual(new["replay"]["count"],len(view["items"])-index-1)
            self.assertNotEqual(new["program"],view["program"])
            print(docket,new["checks"],"outputs,",new["replay"]["count"],"later judgments",flush=True)
            view = new
        self.assertEqual(view["items"][3]["current"].get("repeat"),1)
        self.assertEqual(auto_review.route(service,service.invite()[0],*args[2:]),first)
        info,draft,*_ = auto_review.read(service,*args[2:])
        code,_ = auto_chain.build(service,info,draft,auto_read.GANTZ,[r["current"] for r in view["items"]])
        self.assertEqual(rolling.digest(code),view["program"])
        (ROOT/"build").mkdir(exist_ok=True)
        (ROOT/"build/AutoOverlayCorrected.lean").write_text(code)
