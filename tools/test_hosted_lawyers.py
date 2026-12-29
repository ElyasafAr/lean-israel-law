"""The hosted workspace runs without a discovery index or model weights."""
import unittest
import test_legal_opinions
from intake import hosted, auto_review


class HostedLawyers(unittest.TestCase):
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
