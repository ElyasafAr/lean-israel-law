import copy
import io
import json
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

from intake.github import Conflict
from intake.service import Error, Preview, Service
from intake.validation import check
from intake.web import Application
import contribute


def valid(section):
    return dict(section["draft"], quote=section["text"][:40], effect="Fictional test outcome",
                limits="Synthetic condition for tests only.", facts={"flag": "Bool", "days": "Nat"},
                when="flag and days <= 14", requires="days < 15",
                examples=[dict(input=dict(flag=True, days=d), supports=d <= 14) for d in (14, 15)])


class Backend(Preview):
    demo = False

    def __init__(self):
        self.reserved = False
        self.published = []
        self.review_state = "in_review"

    def reserve(self, job, title):
        if self.reserved:
            raise Conflict("Someone else claimed this section.")
        self.reserved = True
        return 24, 1000 + 7 * 86400

    def publish(self, job, title):
        self.published.append(job)
        return 66, f"head-{job['version']}"

    def review(self, job):
        return self.review_state, [dict(author="tester", key="", text="Please check day zero.")]


class TestIntake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queue = contribute.inventory()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "state.sqlite"
        self.now = 1000
        self.backend = Backend()
        self.service = Service(self.path, self.backend, queue=self.queue, now=lambda: self.now)
        self.number, self.token = self.service.invite("Volunteer")
        self.owner = self.service.auth(self.token)
        self.other = self.service.auth(self.service.invite()[1])
        self.app = Application(self.service)

    def request(self, method, path, data=None, *, token=None, origin="", query=""):
        body = (data if isinstance(data, bytes) else json.dumps(data).encode())
        env = {"PATH_INFO": path, "REQUEST_METHOD": method, "QUERY_STRING": query,
               "HTTP_ORIGIN": origin, "HTTP_HOST": "intake.test", "wsgi.url_scheme": "https",
               "wsgi.input": io.BytesIO(body), "CONTENT_TYPE": "application/json",
               "CONTENT_LENGTH": str(len(body)), "HTTP_AUTHORIZATION": "Bearer " +
               (token if token is not None else self.token)}
        result = []
        response = self.app(env, lambda status, headers: result.append((int(status[:3]), dict(headers))))
        self.assertEqual(result[0][1]["Cache-Control"], "no-store")
        return result[0][0], json.loads(response[0])

    def reserve(self, size=1):
        offer = self.service.tasks(size)
        claim = {"keys": offer["keys"], "publish": True}
        status, job = self.request("POST", "/claim", claim)
        self.assertEqual((status, job["state"]), (202, "reserving"))
        self.assertEqual(self.service.claim(self.owner, claim)["id"], job["id"])
        self.assertTrue(self.service.work())
        self.id = job["id"]
        self.url = "/submissions/" + self.id
        self.assertEqual(self.status()["state"], "claimed")
        return {s["key"]: valid(s) for s in job["sections"]}

    def status(self):
        return self.request("GET", self.url)[1]

    def submit(self, drafts, version=0):
        return self.request("POST", "/submit", dict(id=self.id, version=version, drafts=drafts,
                                                      publish=True, credit=True))

    def test_submit_lean_fix_and_human_review(self):
        drafts = self.reserve(5)
        key = next(iter(drafts))
        broken = copy.deepcopy(drafts[key])
        broken["examples"][1]["input"]["days"] = 12
        data = {**drafts, key: broken}
        self.assertEqual(self.submit(data)[0], 202)
        self.assertEqual(self.submit(data)[1]["version"], 1)
        self.service.work()
        self.assertEqual(self.status()["state"], "needs_changes")
        self.assertIn("Example 2", self.status()["problems"][key][0])
        self.assertEqual(self.backend.published, [])
        patch = dict(drafts={key: drafts[key]}, version=1, publish=True)
        self.assertEqual(self.request("PATCH", self.url, patch)[1]["version"], 2)
        self.service.work()
        self.assertEqual(self.status()["state"], "publishing")
        # Restart the worker after checking, before publishing.
        self.service = Service(self.path, self.backend, queue=self.queue, now=lambda: self.now)
        self.app = Application(self.service)
        self.service.work()
        self.assertEqual(len(self.backend.published), 1)
        self.assertEqual(self.backend.published[0]["drafts"], drafts)
        self.assertEqual(self.status()["state"], "in_review")
        self.assertNotIn("pr", self.status())
        self.backend.review_state = "changes_requested"
        self.now += 44
        self.assertFalse(self.status()["refreshing"])
        self.now += 1
        self.assertTrue(self.status()["refreshing"])
        due = self.now
        self.now += 2
        self.assertTrue(self.status()["refreshing"])
        with self.service.transaction() as db:
            self.assertEqual(db.execute("SELECT due FROM jobs WHERE id=?", (self.id,)).fetchone()[0], due)
        self.service.work()
        self.assertFalse(self.status()["refreshing"])
        self.assertEqual(self.status()["feedback"][0]["text"], "Please check day zero.")
        self.assertEqual(self.status()["state"], "changes_requested")
        drafts[key]["limits"] = "Day zero is included in this example."
        patch.update(version=2, drafts={key: drafts[key]})
        self.assertEqual(self.request("PATCH", self.url, patch)[0], 202)
        self.service.work()
        self.service.work()
        self.assertEqual(self.backend.published[-1]["pr"], 66)
        self.assertFalse(self.status()["feedback"][0]["current"])
        self.backend.review_state = "merged"
        self.now += 3610
        self.service.work()
        self.assertEqual(self.status()["state"], "merged")
        self.assertEqual(self.submit(data, 3)[0], 409)

    def test_auth_scope_consent_and_expiry(self):
        self.assertEqual(self.request("GET", "/submissions", token="wrong")[0], 401)
        self.assertEqual(self.request("GET", "/tasks", origin="https://elsewhere.test")[0], 403)
        offer = self.service.tasks(1)
        self.assertEqual(self.request("POST", "/claim", dict(keys=offer["keys"]))[0], 400)
        drafts = self.reserve()
        self.assertEqual(self.request("POST", "/submit", dict(id=self.id, drafts=drafts, version=0))[0], 400)
        with self.assertRaises(Error) as raised:
            self.service.status(self.other, self.id)
        self.assertEqual(raised.exception.status, 404)
        with self.assertRaises(Error):
            self.service.submit(self.other, self.id, dict(version=0, drafts=drafts, publish=True))
        self.assertEqual(self.service.listing(self.other)["submissions"], [])
        self.assertEqual(self.submit({"../../wrong": {}})[0], 400)
        self.assertEqual(self.submit(drafts, 99)[0], 409)
        self.now += 7 * 86400
        self.assertEqual(self.submit(drafts)[0], 409)
        self.assertEqual(self.status()["state"], "expired")
        new_token = self.service.rotate(self.number)
        self.assertEqual(self.request("GET", self.url)[0], 401)
        self.assertEqual(self.request("GET", self.url, token=new_token)[0], 200)
        self.service.rotate(self.number, revoke=True)
        self.assertEqual(self.request("GET", self.url, token=new_token)[0], 401)

    def test_one_winner_per_section(self):
        _, offer = self.request("GET", "/tasks", query="size=10")
        self.assertEqual(len(offer["keys"]), 10)
        data = dict(publish=True, keys=offer["keys"])

        def claim(owner):
            try:
                return self.service.claim(owner, data)["state"]
            except Error as exc:
                return exc.status

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(claim, [self.owner, self.other]), [409, "reserving"])
        self.backend.reserved = True
        self.service.work()
        rows = [r for a in [self.owner, self.other] for r in self.service.listing(a)["submissions"]]
        self.assertEqual(rows[0]["state"], "conflict")

    def test_reject_malformed_data_before_proof(self):
        self.assertEqual(self.request("GET", "/tasks", query="size=3")[0], 400)
        self.assertEqual(self.request("POST", "/claim", b'{"keys": [],"keys": []}')[0], 400)
        self.assertEqual(self.request("POST", "/claim", b'{"keys":NaN}')[0], 400)
        self.assertEqual(self.request("POST", "/submit", b'x' * 410000)[0], 413)
        self.assertEqual(self.request("POST", "/claim", {"keys": ["unknown"], "publish": True})[0], 400)
        drafts = self.reserve()
        k = next(iter(drafts))
        self.assertEqual(self.submit({k: {"effect": "x" * 34000}})[0], 413)
        runner = Mock()
        for invalid in (dict(human=True), dict(quote="missing from the source"),
                        dict(when="foreignCall()"), dict(source="old revision")):
            errors = check(self.queue, {k: {**drafts[k], **invalid}}, runner)
            self.assertIn(k, errors)
        runner.assert_not_called()

    def test_transient_failure_does_not_publish_unchecked_drafts(self):
        drafts = self.reserve()
        self.service.validator = Mock(side_effect=[TimeoutError(), {}])
        self.submit(drafts)
        with self.assertLogs(level="WARNING"):
            self.service.work()
        self.assertEqual(self.status()["state"], "queued")
        self.assertFalse(self.service.work())
        self.assertEqual(self.backend.published, [])
        self.now += 12
        self.service.work()
        self.service.work()
        self.assertEqual(self.status()["state"], "in_review")

    def test_lean_timeout_is_actionable_per_section(self):
        drafts = self.reserve()
        errors = check(self.queue, drafts, Mock(side_effect=subprocess.TimeoutExpired("lean", 45)))
        self.assertIn("timed out", errors[next(iter(drafts))][0])

    def test_bool_fix_is_a_new_version_even_when_numeric_value_is_equal(self):
        drafts = self.reserve()
        key = next(iter(drafts))
        drafts[key]["examples"][0]["input"]["flag"] = 1
        self.submit(drafts)
        self.service.work()
        self.assertEqual(self.status()["state"], "needs_changes")
        drafts[key]["examples"][0]["input"]["flag"] = True
        self.assertEqual(self.submit(drafts, 1)[1]["version"], 2)

    def test_local_preview_never_writes_to_github(self):
        self.service.backend = Preview()
        self.service.validator = lambda q, drafts: {}
        self.submit(self.reserve())
        self.service.work()
        self.assertEqual(self.status()["state"], "previewed")
        self.assertFalse(self.service.work())
