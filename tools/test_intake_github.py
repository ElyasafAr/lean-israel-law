"""GitHub contract tests. No network or real credentials."""
import copy
from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from intake.github import GitHub, Conflict


class Fixture(GitHub):
    def __init__(self):
        super().__init__("team/law", "intake-bot", "/unused")
        self.sources = {"tools/rule_drafts.py": "compiler"}
        self.files = dict(self.sources)
        self.issues, self.pulls, self.branches, self.writes = [], [], {}, []
        self.commits = {"main-sha": {"tree": {"sha": "base-tree"}}}
        self.replies = {}
        self.cut_off = False
        self.drop = None
        self.issue_lag = self.pull_lag = 0

    def api(self, path, method="GET", data=None, *, missing=False):
        path = path.split("?")[0]
        if method == "GET":
            if path == "commits/main":
                return {"sha": "main-sha", "commit": self.commits["main-sha"]}
            if path == "git/trees/base-tree":
                return dict(truncated=self.cut_off, tree=[
                    dict(type="blob", path=p, sha=h) for p, h in self.files.items()])
            if path == "issues":
                if self.issues and self.issue_lag:
                    self.issue_lag -= 1
                    return []
                return self.issues
            if path == "pulls":
                if self.pulls:
                    head = self.pulls[0]["head"]
                    latest = self.branches["heads/" + head["ref"]]
                    if self.pull_lag and head["sha"] != latest:
                        self.pull_lag -= 1
                    else:
                        head["sha"] = latest
                return self.pulls
            if path.startswith("git/commits/"):
                return self.commits[path.split("/")[-1]]
            if path.startswith("git/ref/heads/"):
                self.assert_missing = missing
                ref = self.branches.get(path[len("git/ref/"):])
                return {"object": {"sha": ref}} if ref else None
            if path == "pulls/50":
                return self.pulls[0]
            return self.replies[path]
        self.writes.append((path, method, copy.deepcopy(data)))
        if path == "issues":
            result = dict(data, number=42, state="open", user={"login": self.login},
                          created_at=datetime.now(timezone.utc).isoformat())
            self.issues.append(result)
        elif path == "git/trees":
            result = {"sha": "files-" + str(len(self.commits))}
        elif path == "git/commits":
            sha = "commit-" + str(len(self.commits))
            result = dict(sha=sha, tree={"sha":data["tree"]}, message=data["message"],
                          parents=[{"sha":p} for p in data["parents"]])
            self.commits[sha] = result
        elif path == "git/refs":
            self.branches[data["ref"][len("refs/"):]] = data["sha"]
            result = {}
        elif path.startswith("git/refs/heads/"):
            self.branches[path[len("git/refs/"):]] = data["sha"]
            result = {}
        elif path == "pulls":
            result = dict(number=50, state="open", merged_at=None, user={"login":self.login},
                          base={"ref":data["base"]}, head={"repo":{"full_name":self.repo},
                          "ref":data["head"], "sha":self.branches["heads/" + data["head"]]})
            self.pulls.append(result)
        else:
            raise AssertionError("Unexpected write " + path)
        if self.drop == path:
            self.drop = None
            raise TimeoutError("The server committed the write but the response was lost")
        return result


class TestGitHub(unittest.TestCase):
    def setUp(self):
        self.backend = Fixture()
        self.key = "R3099041L4793"
        self.job = dict(id="a"*32, keys=[self.key], version=1, pr=None, head=None,
                        drafts={self.key: {"effect":"test only"}}, credit="", feedback=[])

    def reserve(self):
        self.job["issue"], _ = self.backend.reserve(self.job, "Test title")
        self.assertEqual(self.job["issue"], 42)

    def publish(self):
        self.job["pr"], self.job["head"] = self.backend.publish(self.job, "Test title")
        self.assertEqual(self.job["pr"], 50)

    def test_publish_and_correct_on_one_branch(self):
        self.reserve()
        self.publish()
        first = self.job["head"]
        self.job["version"] += 1
        self.job["drafts"][self.key]["effect"] = "revised"
        self.publish()
        self.assertEqual(len(self.backend.pulls), 1)
        self.assertEqual(self.backend.commits[self.job["head"]]["parents"], [{"sha":first}])
        self.assertEqual(list(self.backend.branches), ["heads/codex/intake-" + self.job["id"]])
        for path, method, body in self.backend.writes:
            self.assertNotIn("merge", path)
            if path == "git/trees":
                self.assertEqual([f["path"] for f in body["tree"]], ["contributions/drafts/" + self.key + ".json"])
            elif method == "PATCH":
                self.assertFalse(body["force"])
            elif path == "pulls":
                self.assertIn("Closes #42", body["body"])
                self.assertIn("Anonymous", body["body"])
                self.assertEqual(body["base"], "main")

    @patch("intake.github.time.sleep")
    def test_wait_for_github_to_show_the_exact_revision(self, sleep):
        self.backend.issue_lag = 1
        self.reserve()
        sleep.assert_called_once()
        self.publish()
        first = self.job["head"]
        self.job["version"] += 1
        self.job["drafts"][self.key]["effect"] = "revised"
        self.backend.pull_lag = 4
        with self.assertRaisesRegex(RuntimeError, "Unconfirmed review"):
            self.publish()
        self.assertEqual(self.backend.pulls[0]["head"]["sha"], first)
        writes = len(self.backend.writes)
        self.publish()
        self.assertNotEqual(self.job["head"], first)
        self.assertEqual(self.backend.pulls[0]["head"]["sha"], self.job["head"])
        self.assertEqual(len(self.backend.writes), writes)
        self.assertEqual(len(self.backend.issues), 1)
        self.assertEqual(len(self.backend.pulls), 1)

    def test_recover_after_lost_responses(self):
        for route in ["issues", "git/refs", "pulls"]:
            self.backend.drop = route
            with self.assertRaises(TimeoutError):
                self.reserve() if route == "issues" else self.publish()
            if route == "issues":
                self.reserve()
        self.publish()
        self.assertEqual(len(self.backend.issues), 1)
        self.assertEqual(len(self.backend.pulls), 1)
        self.assertEqual(len(self.backend.commits), 2)

    def test_never_overwrite_maintainer_edits_or_landed_work(self):
        self.reserve()
        self.publish()
        self.backend.branches["heads/codex/intake-" + self.job["id"]] = "maintainer"
        self.backend.commits["maintainer"] = {"message":"manual correction"}
        writes = len(self.backend.writes)
        with self.assertRaises(Conflict):
            self.publish()
        self.backend.files["contributions/drafts/" + self.key + ".json"] = "landed"
        with self.assertRaises(Conflict):
            self.publish()
        self.assertEqual(len(self.backend.writes), writes)

    def test_competing_claim_and_repo_drift(self):
        self.reserve()
        other = {**self.job, "id":"d"*32}
        with self.assertRaises(Conflict):
            self.backend.reserve(other, "Test")
        self.backend.cut_off = True
        with self.assertRaises(RuntimeError):
            self.publish()
        self.backend.cut_off = False
        self.backend.files["tools/rule_drafts.py"] = "changed"
        with self.assertRaises(RuntimeError):
            self.publish()
        self.assertEqual(len(self.backend.writes), 1)

    def test_review_comments_and_final_states(self):
        self.reserve()
        self.publish()
        person = dict(author_association="OWNER", user=dict(login="maintainer"))
        self.backend.replies = {
            "issues/50/comments": [dict(person, body="Untrusted", author_association="NONE")],
            "pulls/50/comments": [dict(person, body="Check day 15", path="contributions/drafts/" + self.key + ".json")],
            "pulls/50/reviews": [dict(person, body="Please revise", state="CHANGES_REQUESTED",
                                      commit_id=self.job["head"])]}
        state, notes = self.backend.review(self.job)
        self.assertEqual(state, "changes_requested")
        self.assertEqual([x["text"] for x in notes], ["Check day 15", "Please revise"])
        self.assertEqual(notes[0]["key"], self.key)
        self.backend.replies["pulls/50/reviews"].append(
            dict(person, body="Resolved", state="APPROVED", commit_id=self.job["head"]))
        self.assertEqual(self.backend.review(self.job)[0], "in_review")
        self.backend.replies["pulls/50/reviews"].pop()
        self.job["head"] = "revised"
        self.assertEqual(self.backend.review(self.job)[0], "in_review")
        self.backend.pulls[0]["state"] = "closed"
        self.assertEqual(self.backend.review(self.job)[0], "closed")
        self.backend.pulls[0]["merged_at"] = "today"
        state, final_notes = self.backend.review(self.job)
        self.assertEqual(state, "merged")
        self.assertEqual(final_notes[0]["text"], "Check day 15")
